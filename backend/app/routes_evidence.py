"""Evidence collection, verification, discrepancies, handover and utilisation (FR-05, FR-06, FR-08, FR-09)."""
import hashlib
import json
import logging
from datetime import date, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai
from .analysis import haversine_m, run_rules
from .db import SessionLocal, get_db
from .models import (DISCREPANCY_CATEGORIES, DISCREPANCY_STATUSES, EVIDENCE_STATUSES, HANDOVER_STATUSES, SEVERITIES,
                     Discrepancy, Document, Evidence, EvidenceFile, Handover, Membership, Milestone, Project, User,
                     UtilisationCheck, VerificationDecision)
from .security import Actor, audit, current_actor, get_project_for, project_org_ids, require_roles
from .serial import decision_dict, discrepancy_dict, evidence_dict, handover_dict, utilisation_dict
from .storage import dhash, exif_metadata, file_path, is_image, store_file

log = logging.getLogger("fieldproof.evidence")
router = APIRouter(prefix="/api")

REVIEWERS = ("verifier", "portfolio_manager")
INVESTIGATORS = ("verifier", "portfolio_manager", "org_admin")


# ---------------------------------------------------------------- evidence submission

def _check_kind_allowed(actor: Actor, p: Project, kind: str):
    if actor.role == "viewer":
        raise HTTPException(403, "Viewers cannot submit evidence")
    delivery_orgs = {p.contractor_org_id, p.implementer_org_id} - {None}
    if kind == "contractor_report" and actor.role not in ("project_manager", "org_admin"):
        raise HTTPException(403, "Progress reports are submitted by the project manager of the implementing organisation")
    if kind == "field_inspection":
        if actor.role not in ("field_officer", "verifier"):
            raise HTTPException(403, "Field inspections are submitted by field officers or verifiers")
        if actor.org_id in delivery_orgs:
            raise HTTPException(403, "Independent field inspections cannot come from the contractor or implementer")


def _ai_assess(evidence_id: str):
    """Background job: AI evidence comparison. Stores a labelled suggestion, then re-runs rules."""
    db = SessionLocal()
    try:
        ev = db.get(Evidence, evidence_id)
        if not ev or not ev.milestone_id:
            return
        images = [(f.document.mime, file_path(f.document).read_bytes()) for f in ev.files if is_image(f.document.mime)]
        if not images:
            return
        m = db.get(Milestone, ev.milestone_id)
        try:
            result = ai.assess_evidence(
                {"name": m.name, "description": m.description, "deliverables": m.deliverables,
                 "completion_criteria": m.completion_criteria},
                {"kind": ev.kind, "description": ev.description, "claimed_pct": ev.claimed_pct, "observed_pct": ev.observed_pct},
                images)
            result.update({"_label": "AI-generated observation. Not a verification decision.", "_model": ai.model_label(vision=True),
                           "_at": datetime.now().isoformat()})
        except Exception as e:
            result = {"_label": "AI evidence comparison unavailable", "error": str(e)[:300]}
        ev.ai_observations = result
        audit(db, None, "evidence.ai_assessed", "evidence", ev.id, ev.project_id,
              {"assessment": result.get("assessment"), "model": result.get("_model"), "error": result.get("error")})
        run_rules(db, db.get(Project, ev.project_id), None)
        db.commit()
    except Exception:
        log.exception("AI assessment failed for %s", evidence_id)
        db.rollback()
    finally:
        db.close()


@router.post("/projects/{pid}/voice-note")
async def voice_note(pid: str, audio: UploadFile = File(...), language: str = Form(""), actor: Actor = Depends(current_actor),
                     db: Session = Depends(get_db)):
    """Transcribe a spoken field note (Hausa, Yoruba, Pidgin, English...) and draft a structured inspection from it.
    Returns a draft only; nothing is recorded as evidence until the person submits it (with the audio attached)."""
    p = get_project_for(db, pid, actor)
    if not ai.voice_enabled():
        raise HTTPException(503, "Voice transcription needs GROQ_API_KEY on the server. Type the note instead; the audio can still be attached.")
    data = await audio.read()
    if not data or len(data) > 25 * 1024 * 1024:
        raise HTTPException(400, "Audio must be between 1 byte and 25 MB")
    try:
        tr = ai.transcribe(data, audio.filename or "voice-note.webm", audio.content_type or "audio/webm", language or None)
        if not tr["text"]:
            raise HTTPException(422, "No speech was recognised in the recording.")
        ms = [{"id": m.id, "seq": m.seq, "name": m.name, "required_evidence": list(m.required_evidence or [])} for m in p.milestones]
        draft = ai.structure_voice_note(tr["text"], language or None, ms, p.name)
    except HTTPException:
        raise
    except Exception as e:
        log.warning("voice note failed: %s", e)
        raise HTTPException(502, f"Voice processing failed: {e}")
    audit(db, actor, "voice_note.transcribed", "project", p.id, p.id,
          {"audio_sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "language_hint": language,
           "detected_language": draft.get("detected_language"), "model": f"groq:{ai.WHISPER_MODEL} + {ai.model_label()}"})
    db.commit()
    return {"transcript": tr["text"], "whisper_language": tr["language"], "duration_s": tr["duration_s"],
            "audio_sha256": hashlib.sha256(data).hexdigest(), "draft": draft,
            "engine": f"groq:{ai.WHISPER_MODEL} + {ai.model_label()}"}


@router.post("/projects/{pid}/evidence")
async def submit_evidence(
    pid: str,
    background: BackgroundTasks,
    meta: str = Form(..., description="JSON: kind, milestone_id, description, claimed_pct, observed_pct, satisfies, "
                                      "lat, lng, gps_accuracy_m, captured_at, client_submission_id, consent_recorded"),
    files: list[UploadFile] = File(default=[]),
    actor: Actor = Depends(current_actor),
    db: Session = Depends(get_db),
):
    p = get_project_for(db, pid, actor)
    try:
        m = json.loads(meta)
    except json.JSONDecodeError:
        raise HTTPException(400, "meta must be JSON")
    kind = m.get("kind", "field_inspection")
    _check_kind_allowed(actor, p, kind)

    # Idempotency: an offline client retrying the same submission gets the original record back.
    csid = m.get("client_submission_id")
    if csid:
        existing = db.scalar(select(Evidence).where(Evidence.submitter_id == actor.id, Evidence.client_submission_id == csid))
        if existing:
            return {**evidence_dict(db, existing), "duplicate_submission": True}

    mid = m.get("milestone_id") or None
    ms = None
    if mid:
        ms = db.get(Milestone, mid)
        if not ms or ms.project_id != p.id:
            raise HTTPException(400, "Milestone does not belong to this project")
    if kind == "contractor_report" and (m.get("claimed_pct") is None or not ms):
        raise HTTPException(400, "A progress report needs a milestone and a claimed completion %")
    if kind == "beneficiary_feedback" and not m.get("consent_recorded"):
        raise HTTPException(400, "Record the beneficiary's consent before submitting identifiable feedback")

    captured = m.get("captured_at")
    ev = Evidence(
        project_id=p.id, milestone_id=mid, kind=kind, submitter_id=actor.id, submitter_org_id=actor.org_id,
        client_submission_id=csid, description=m.get("description", ""),
        claimed_pct=m.get("claimed_pct") if kind == "contractor_report" else None,
        observed_pct=m.get("observed_pct") if kind == "field_inspection" else None,
        satisfies=[s for s in (m.get("satisfies") or []) if not ms or s in (ms.required_evidence or [])],
        lat=m.get("lat"), lng=m.get("lng"), gps_accuracy_m=m.get("gps_accuracy_m"),
        captured_at=datetime.fromisoformat(captured) if captured else None,
        consent_recorded=bool(m.get("consent_recorded")),
    )
    db.add(ev)
    db.flush()

    for up in files:
        data = await up.read()
        if not data:
            continue
        doc = store_file(db, p.id, "evidence_media", up.filename or "media", up.content_type or "", data, actor.id)
        exif = exif_metadata(data) if is_image(doc.mime) else None
        db.add(EvidenceFile(evidence_id=ev.id, document_id=doc.id, phash=dhash(data) if is_image(doc.mime) else None, exif=exif))
        if ev.lat is None and exif and "gps_lat" in exif:  # fall back to extracted metadata, recorded as such
            ev.lat, ev.lng = exif["gps_lat"], exif["gps_lng"]
    db.flush()
    db.refresh(ev)

    if ev.lat is not None and ev.lng is not None and p.lat is not None:
        ev.distance_from_site_m = round(haversine_m(ev.lat, ev.lng, p.lat, p.lng), 1)

    if kind == "contractor_report" and ms:
        prev = ms.reported_pct
        ms.reported_pct = float(ev.claimed_pct)
        audit(db, actor, "milestone.progress_reported", "milestone", ms.id, p.id,
              {"from": prev, "to": ms.reported_pct, "evidence_id": ev.id})

    audit(db, actor, "evidence.submitted", "evidence", ev.id, p.id, {
        "kind": kind, "milestone_id": mid, "claimed_pct": ev.claimed_pct, "observed_pct": ev.observed_pct,
        "files": [{"document_id": f.document_id, "sha256": f.document.sha256} for f in ev.files],
        "lat": ev.lat, "lng": ev.lng, "distance_from_site_m": ev.distance_from_site_m})
    new = run_rules(db, p, actor)
    db.commit()

    if ai.ai_enabled() and any(is_image(f.document.mime) for f in ev.files):
        background.add_task(_ai_assess, ev.id)  # evidence processing is asynchronous (NFR-04)

    out = evidence_dict(db, ev)
    out["new_discrepancies"] = [discrepancy_dict(db, d) for d in new]
    return out


@router.get("/projects/{pid}/evidence")
def list_evidence(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    return [evidence_dict(db, e) for e in db.scalars(select(Evidence).where(Evidence.project_id == p.id)
                                                     .order_by(Evidence.submitted_at.desc()))]


@router.get("/evidence/{eid}")
def get_evidence(eid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    e = db.get(Evidence, eid)
    if not e:
        raise HTTPException(404)
    get_project_for(db, e.project_id, actor)
    out = evidence_dict(db, e)
    # FR-06 helpers: prior submissions on the same milestone for side-by-side comparison
    if e.milestone_id:
        out["related"] = [evidence_dict(db, o, with_decisions=False) for o in db.scalars(
            select(Evidence).where(Evidence.milestone_id == e.milestone_id, Evidence.id != e.id).order_by(Evidence.submitted_at))]
    return out


@router.post("/evidence/{eid}/reassess")
def reassess(eid: str, background: BackgroundTasks, actor: Actor = Depends(require_roles(*REVIEWERS)), db: Session = Depends(get_db)):
    e = db.get(Evidence, eid)
    if not e:
        raise HTTPException(404)
    get_project_for(db, e.project_id, actor)
    if not ai.ai_enabled():
        raise HTTPException(503, "AI is not configured")
    background.add_task(_ai_assess, e.id)
    return {"queued": True}


# ---------------------------------------------------------------- verification

@router.get("/verification-queue")
def queue(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    o = actor.org_id
    rows = db.scalars(select(Evidence).join(Project, Project.id == Evidence.project_id)
                      .where(Evidence.status.in_(("submitted", "under_review", "requires_additional_evidence", "disputed")))
                      .order_by(Evidence.submitted_at))
    out = []
    for e in rows:
        p = db.get(Project, e.project_id)
        if o not in project_org_ids(p):
            continue
        d = evidence_dict(db, e, with_decisions=False)
        d["project"] = {"id": p.id, "ref": p.ref, "name": p.name}
        d["milestone"] = next((mm.name for mm in p.milestones if mm.id == e.milestone_id), None)
        d["can_review"] = actor.role in REVIEWERS and e.submitter_org_id != actor.org_id and e.submitter_id != actor.id
        out.append(d)
    return out


class DecisionIn(BaseModel):
    decision: str
    checks: dict = {}
    verified_pct: float | None = None
    notes: str = ""


@router.post("/evidence/{eid}/decisions")
def decide(eid: str, body: DecisionIn, actor: Actor = Depends(require_roles(*REVIEWERS)), db: Session = Depends(get_db)):
    e = db.get(Evidence, eid)
    if not e:
        raise HTTPException(404)
    p = get_project_for(db, e.project_id, actor)
    if body.decision not in EVIDENCE_STATUSES or body.decision == "submitted":
        raise HTTPException(400, f"decision must be one of {EVIDENCE_STATUSES[1:]}")
    # Separation of duties: nobody approves their own organisation's evidence.
    if e.submitter_id == actor.id or e.submitter_org_id == actor.org_id:
        raise HTTPException(403, "You cannot issue a verification decision on evidence submitted by your own organisation")
    if actor.org_id in {p.contractor_org_id, p.implementer_org_id}:
        raise HTTPException(403, "Delivery organisations cannot verify evidence on their own project")
    if body.decision in ("rejected", "requires_additional_evidence", "disputed") and not body.notes.strip():
        raise HTTPException(400, "Notes are required for this decision")
    d = VerificationDecision(evidence_id=e.id, reviewer_id=actor.id, **body.model_dump())
    db.add(d)
    prev = e.status
    e.status = body.decision
    db.flush()
    audit(db, actor, "evidence.decision", "verification_decision", d.id, p.id,
          {"evidence_id": e.id, "from": prev, "to": body.decision, "verified_pct": body.verified_pct, "checks": body.checks,
           "notes": body.notes})
    run_rules(db, p, actor)
    db.commit()
    return decision_dict(db, d)


# ---------------------------------------------------------------- discrepancies

@router.get("/projects/{pid}/discrepancies")
def list_discrepancies(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    rows = [discrepancy_dict(db, d) for d in db.scalars(select(Discrepancy).where(Discrepancy.project_id == p.id))]
    return sorted(rows, key=lambda d: (d["status"] in ("resolved", "dismissed"), order.get(d["severity"], 9), d["created_at"]))


@router.post("/projects/{pid}/discrepancies/scan")
def scan(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    new = run_rules(db, p, actor)
    db.commit()
    return [discrepancy_dict(db, d) for d in new]


class ManualDiscrepancyIn(BaseModel):
    category: str
    title: str
    description: str
    severity: str
    milestone_id: str | None = None
    evidence_refs: list[str] = []


@router.post("/projects/{pid}/discrepancies")
def manual_discrepancy(pid: str, body: ManualDiscrepancyIn, actor: Actor = Depends(require_roles(*INVESTIGATORS, "field_officer")),
                       db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if body.category not in DISCREPANCY_CATEGORIES or body.severity not in SEVERITIES:
        raise HTTPException(400, "Invalid category or severity")
    d = Discrepancy(project_id=p.id, detection_method="manual", severity_basis=f"reviewer assessment by {actor.user.name}",
                    **body.model_dump())
    db.add(d)
    db.flush()
    audit(db, actor, "discrepancy.raised", "discrepancy", d.id, p.id, body.model_dump())
    db.commit()
    return discrepancy_dict(db, d)


class DiscrepancyUpdate(BaseModel):
    status: str | None = None
    assigned_to: str | None = None
    severity: str | None = None
    resolution_notes: str | None = None


@router.patch("/discrepancies/{did}")
def update_discrepancy(did: str, body: DiscrepancyUpdate, actor: Actor = Depends(require_roles(*INVESTIGATORS)),
                       db: Session = Depends(get_db)):
    d = db.get(Discrepancy, did)
    if not d:
        raise HTTPException(404)
    p = get_project_for(db, d.project_id, actor)
    changes = {}
    if body.status:
        if body.status not in DISCREPANCY_STATUSES:
            raise HTTPException(400, f"status must be one of {DISCREPANCY_STATUSES}")
        if body.status in ("resolved", "dismissed") and not (body.resolution_notes or d.resolution_notes).strip():
            raise HTTPException(400, "Resolution notes are required to resolve or dismiss a discrepancy")
        changes["status"] = {"from": d.status, "to": body.status}
        d.status = body.status
    if body.assigned_to is not None:
        u = db.get(User, body.assigned_to)
        if not u:
            raise HTTPException(400, "Unknown user")
        orgs = {m.org_id for m in u.memberships}
        if orgs & {p.contractor_org_id, p.implementer_org_id}:
            raise HTTPException(400, "Assign an independent reviewer, not a member of the delivery organisation")
        changes["assigned_to"] = {"from": d.assigned_to, "to": u.id}
        d.assigned_to = u.id
        if d.status == "open":
            d.status = "under_investigation"
    if body.severity:
        if body.severity not in SEVERITIES:
            raise HTTPException(400, "Invalid severity")
        changes["severity"] = {"from": d.severity, "to": body.severity}
        d.severity = body.severity
        d.severity_basis += f" | adjusted by reviewer {actor.user.name}"
    if body.resolution_notes is not None:
        changes["resolution_notes"] = body.resolution_notes
        d.resolution_notes = body.resolution_notes
    audit(db, actor, "discrepancy.updated", "discrepancy", d.id, p.id, changes)
    db.commit()
    return discrepancy_dict(db, d)


@router.get("/projects/{pid}/reviewers")
def reviewers(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Users eligible to be assigned as independent reviewers on this project."""
    p = get_project_for(db, pid, actor)
    eligible_orgs = project_org_ids(p) - {p.contractor_org_id, p.implementer_org_id}
    rows = db.scalars(select(Membership).where(Membership.org_id.in_(eligible_orgs), Membership.role.in_(("verifier", "portfolio_manager", "field_officer"))))
    return [{"user_id": m.user_id, "name": m.user.name, "role": m.role, "org": m.org.name} for m in rows]


# ---------------------------------------------------------------- handover & utilisation

class HandoverIn(BaseModel):
    handover_date: date | None = None
    receiving_institution: str = ""
    document_id: str | None = None
    notes: str = ""


@router.post("/projects/{pid}/handovers")
def record_handover(pid: str, body: HandoverIn, actor: Actor = Depends(require_roles("project_manager", "portfolio_manager", "org_admin")),
                    db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if body.document_id:
        doc = db.get(Document, body.document_id)
        if not doc or doc.project_id != p.id:
            raise HTTPException(400, "Document does not belong to this project")
    h = Handover(project_id=p.id, recorded_by=actor.id, **body.model_dump())
    db.add(h)
    db.flush()
    if p.handover_status in ("not_completed", "completed_awaiting_handover"):
        p.handover_status = "handed_over"
        p.lifecycle_stage = "completed_handover"
    audit(db, actor, "handover.recorded", "handover", h.id, p.id, body.model_dump())
    run_rules(db, p, actor)
    db.commit()
    return handover_dict(db, h)


@router.post("/handovers/{hid}/verify")
def verify_handover(hid: str, actor: Actor = Depends(require_roles(*REVIEWERS)), db: Session = Depends(get_db)):
    h = db.get(Handover, hid)
    if not h:
        raise HTTPException(404)
    p = get_project_for(db, h.project_id, actor)
    if actor.org_id in {p.contractor_org_id, p.implementer_org_id}:
        raise HTTPException(403, "Delivery organisations cannot verify their own handover")
    h.verified_by = actor.id
    audit(db, actor, "handover.verified", "handover", h.id, p.id)
    db.commit()
    return handover_dict(db, h)


class UtilisationIn(BaseModel):
    check_date: date
    operational_status: str
    observations: str = ""
    maintenance_issues: str = ""
    beneficiary_feedback: str = ""


@router.post("/projects/{pid}/utilisation-checks")
def add_utilisation(pid: str, body: UtilisationIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if actor.role == "viewer":
        raise HTTPException(403)
    if body.operational_status not in HANDOVER_STATUSES:
        raise HTTPException(400, f"operational_status must be one of {HANDOVER_STATUSES}")
    u = UtilisationCheck(project_id=p.id, recorded_by=actor.id, **body.model_dump())
    db.add(u)
    db.flush()
    if body.operational_status in ("operational", "partially_operational", "non_operational", "requires_reassessment"):
        p.handover_status = body.operational_status
        p.lifecycle_stage = "post_completion"
    audit(db, actor, "utilisation.recorded", "utilisation_check", u.id, p.id, body.model_dump())
    run_rules(db, p, actor)
    db.commit()
    return utilisation_dict(db, u)


@router.get("/projects/{pid}/handover")
def handover_state(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    return {
        "handover_status": p.handover_status,
        "handovers": [handover_dict(db, h) for h in db.scalars(select(Handover).where(Handover.project_id == p.id))],
        "utilisation_checks": [utilisation_dict(db, u) for u in db.scalars(
            select(UtilisationCheck).where(UtilisationCheck.project_id == p.id).order_by(UtilisationCheck.check_date))],
    }
