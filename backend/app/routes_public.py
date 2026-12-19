"""Public transparency (site page, community reports, QR site sign), contractor track records and demo reset."""
import hashlib
import hmac
import io
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .analysis import haversine_m, project_state, run_rules
from .db import BASE_DIR, STORAGE_DIR, Base, engine, get_db
from .models import (COMMUNITY_CATEGORIES, CommunityReport, Discrepancy, Document, Evidence, EvidenceFile, Project, PublicPage)
from .security import SECRET, Actor, audit, current_actor, get_project_for, require_roles
from .serial import org_name, user_name
from .storage import dhash, exif_metadata, is_image

log = logging.getLogger("fieldproof.public")
router = APIRouter(prefix="/api")

MANAGERS = ("org_admin", "portfolio_manager")
TRIAGERS = ("verifier", "portfolio_manager", "org_admin", "field_officer")
CATEGORY_LABEL = {"no_work": "No work happening", "progress_seen": "Work is progressing", "poor_quality": "Poor quality work",
                  "facility_in_use": "Facility is in use", "facility_not_in_use": "Facility not in use", "other": "Other"}


def _origin(request: Request) -> str:
    return (os.environ.get("FIELDPROOF_PUBLIC_URL") or request.headers.get("origin") or "http://localhost:3000").rstrip("/")


def messaging_numbers() -> dict:
    """Phone numbers residents can text or WhatsApp a report to (configured per deployment)."""
    return {"whatsapp": os.environ.get("FIELDPROOF_WHATSAPP_NUMBER") or None, "sms": os.environ.get("FIELDPROOF_SMS_NUMBER") or None}


def _public_project(db: Session, ref: str) -> Project:
    p = db.scalar(select(Project).where(Project.ref == ref))
    page = db.get(PublicPage, p.id) if p else None
    if not p or not page or not page.enabled:
        raise HTTPException(404, "This project has no public page.")
    return p


# ---------------------------------------------------------------- public page

@router.get("/public/projects/{ref}")
def public_project(ref: str, db: Session = Depends(get_db)):
    """What anyone near the site can see: the money, the three progress figures and the inspection dates.
    No personal data, no evidence files, no discrepancy details."""
    p = _public_project(db, ref)
    st = project_state(db, p)
    fin, pr = st["finance"], st["progress"]
    last_insp = max((m["observed_at"] for m in st["milestones"] if m["observed_at"]), default=None)
    reports = db.scalars(select(CommunityReport).where(CommunityReport.project_id == p.id)).all()
    return {
        "ref": p.ref, "name": p.name, "category": p.category, "description": p.description, "location_name": p.location_name,
        "lat": p.lat, "lng": p.lng, "is_simulated": p.is_simulated, "currency": p.currency,
        "funder": org_name(db, p.funder_org_id), "implementer": org_name(db, p.implementer_org_id),
        "contractor": org_name(db, p.contractor_org_id), "monitor": org_name(db, p.monitor_org_id),
        "contract_value": fin["adjusted_contract_value"], "disbursed": fin["disbursed"],
        "disbursed_pct": fin["disbursed_pct_of_contract"],
        "planned_start": p.planned_start.isoformat() if p.planned_start else None,
        "expected_completion": p.expected_completion.isoformat() if p.expected_completion else None,
        "expected_beneficiaries": p.expected_beneficiaries, "objectives": p.objectives,
        "progress": {k: pr[k] for k in ("reported_pct", "observed_pct", "verified_pct")},
        "last_inspection": last_insp,
        "open_discrepancies": st["measures"]["evidence_consistency"]["open_discrepancies"],
        "milestones": [{"seq": m["seq"], "name": m["name"], "due_date": m["due_date"], "reported_pct": m["reported_pct"],
                        "observed_pct": m["observed_pct"], "verified_pct": m["verified_pct"], "inspected_on": (m["observed_at"] or "")[:10] or None}
                       for m in st["milestones"]],
        "community_reports": {"received": len(reports), "accepted": sum(r.status == "accepted" for r in reports),
                              "awaiting_review": sum(r.status == "new" for r in reports)},
        "categories": [{"key": k, "label": CATEGORY_LABEL[k]} for k in COMMUNITY_CATEGORIES],
        "channels": messaging_numbers(),
        "note": "A gap between what the contractor says and what independent inspectors saw is a reason to look closer, "
                "not a finding of wrongdoing.",
    }


_rate: dict[str, list[float]] = defaultdict(list)
_rate_lock = threading.Lock()


def _limit(key: str, n: int, window_s: int):
    now = time.time()
    with _rate_lock:
        hits = [t for t in _rate[key] if now - t < window_s]
        if len(hits) >= n:
            raise HTTPException(429, "Thank you. You have sent several reports already; please try again later.")
        hits.append(now)
        _rate[key] = hits


@router.post("/public/projects/{ref}/reports")
async def community_report(ref: str, request: Request, message: str = Form(...), category: str = Form("other"),
                           lat: float | None = Form(None), lng: float | None = Form(None), name: str = Form(""),
                           contact: str = Form(""), consent: bool = Form(False), photo: UploadFile | None = File(None),
                           db: Session = Depends(get_db)):
    p = _public_project(db, ref)
    message = message.strip()
    if not 5 <= len(message) <= 2000:
        raise HTTPException(400, "Please describe what you saw (5 to 2,000 characters).")
    if category not in COMMUNITY_CATEGORIES:
        category = "other"
    if (name.strip() or contact.strip()) and not consent:
        raise HTTPException(400, "Tick the consent box to share your name or contact, or leave them empty to report anonymously.")
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    src = hmac.new(SECRET, ip.encode(), hashlib.sha256).hexdigest()  # never store the raw address
    _limit(f"{src}:{p.id}", 5, 3600)
    _limit(src, 20, 86400)
    r = CommunityReport(project_id=p.id, category=category, message=message, lat=lat, lng=lng,
                        reporter_name=name.strip()[:200] if consent else "", reporter_contact=contact.strip()[:200] if consent else "",
                        contact_consent=bool(consent and (name.strip() or contact.strip())), source_hash=src)
    if photo is not None:
        data = await photo.read()
        if data:
            if len(data) > 8 * 1024 * 1024 or not is_image(photo.content_type or ""):
                raise HTTPException(400, "The photo must be an image under 8 MB.")
            sha = hashlib.sha256(data).hexdigest()
            path = STORAGE_DIR / "community" / f"{sha}{Path(photo.filename or '').suffix.lower()[:10] or '.jpg'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            r.photo_sha256, r.photo_path, r.photo_mime = sha, str(path.relative_to(STORAGE_DIR)), photo.content_type or "image/jpeg"
    db.add(r)
    db.flush()
    audit(db, None, "community_report.received", "community_report", r.id, p.id,
          {"category": category, "has_photo": bool(r.photo_sha256), "photo_sha256": r.photo_sha256 or None,
           "has_location": lat is not None, "identified": r.contact_consent})
    db.commit()
    return {"id": r.id, "message": "Thank you. Your report was received and will be reviewed by the project's independent monitors."}


# ---------------------------------------------------------------- project-side: public page toggle, reports, triage

def _report_dict(db: Session, r: CommunityReport, p: Project) -> dict:
    dist = round(haversine_m(r.lat, r.lng, p.lat, p.lng)) if r.lat is not None and r.lng is not None and p.lat is not None else None
    return {"id": r.id, "category": r.category, "category_label": CATEGORY_LABEL.get(r.category, r.category), "message": r.message,
            "received_at": r.received_at.isoformat(), "status": r.status, "lat": r.lat, "lng": r.lng, "distance_from_site_m": dist,
            "reporter": r.reporter_name or "Anonymous", "contact": r.reporter_contact if r.contact_consent else "",
            "has_photo": bool(r.photo_sha256), "photo_sha256": r.photo_sha256 or None,
            "triaged_by": user_name(db, r.triaged_by), "triage_notes": r.triage_notes, "evidence_id": r.evidence_id,
            "channel": r.channel or "web"}


@router.get("/projects/{pid}/public-page")
def public_page_state(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    page = db.get(PublicPage, p.id)
    return {"enabled": bool(page and page.enabled), "ref": p.ref}


class ToggleIn(BaseModel):
    enabled: bool


@router.post("/projects/{pid}/public-page")
def set_public_page(pid: str, body: ToggleIn, actor: Actor = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if actor.org_id not in (p.owner_org_id, p.funder_org_id):
        raise HTTPException(403, "Only the project owner or funder can publish a public page")
    page = db.get(PublicPage, p.id) or PublicPage(project_id=p.id)
    page.enabled, page.enabled_by = body.enabled, f"{actor.user.name} ({actor.org_name})"
    db.add(page)
    audit(db, actor, "public_page.enabled" if body.enabled else "public_page.disabled", "project", p.id, p.id)
    db.commit()
    return {"enabled": page.enabled, "ref": p.ref}


@router.get("/projects/{pid}/community-reports")
def list_reports(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    rows = db.scalars(select(CommunityReport).where(CommunityReport.project_id == p.id).order_by(CommunityReport.received_at.desc()))
    can = actor.role in TRIAGERS and actor.org_id not in {p.contractor_org_id, p.implementer_org_id}
    return {"can_triage": can, "reports": [_report_dict(db, r, p) for r in rows]}


@router.get("/community-reports/{rid}/photo")
def report_photo(rid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    r = db.get(CommunityReport, rid)
    if not r or not r.photo_path:
        raise HTTPException(404)
    get_project_for(db, r.project_id, actor)
    return Response((STORAGE_DIR / r.photo_path).read_bytes(), media_type=r.photo_mime)


class TriageIn(BaseModel):
    action: str  # accept | dismiss
    notes: str = ""
    milestone_id: str | None = None


@router.post("/community-reports/{rid}/triage")
def triage(rid: str, body: TriageIn, actor: Actor = Depends(require_roles(*TRIAGERS)), db: Session = Depends(get_db)):
    r = db.get(CommunityReport, rid)
    if not r:
        raise HTTPException(404)
    p = get_project_for(db, r.project_id, actor)
    if actor.org_id in {p.contractor_org_id, p.implementer_org_id}:
        raise HTTPException(403, "Community reports about a project are reviewed by independent organisations, not the delivery team")
    if r.status != "new":
        raise HTTPException(409, f"Already {r.status}")
    if body.action not in ("accept", "dismiss"):
        raise HTTPException(400, "action must be accept or dismiss")
    if body.action == "dismiss" and not body.notes.strip():
        raise HTTPException(400, "Give a reason for dismissing a community report")
    if body.milestone_id and body.milestone_id not in {m.id for m in p.milestones}:
        raise HTTPException(400, "Milestone does not belong to this project")
    r.status, r.triaged_by, r.triage_notes = ("accepted" if body.action == "accept" else "dismissed"), actor.id, body.notes.strip()
    if body.action == "accept":
        ev = Evidence(project_id=p.id, milestone_id=body.milestone_id, kind="beneficiary_feedback", submitter_id=actor.id,
                      submitter_org_id=actor.org_id, client_submission_id=f"community:{r.id}", consent_recorded=r.contact_consent,
                      description=(f"Community report {r.id} via the public site page ({CATEGORY_LABEL.get(r.category, r.category)}): "
                                   f"\"{r.message}\"\n[Received {r.received_at:%Y-%m-%d}; reviewed and accepted by {actor.user.name}"
                                   + (f": {body.notes.strip()}" if body.notes.strip() else "") + "]"),
                      lat=r.lat, lng=r.lng, captured_at=r.received_at)
        if r.lat is not None and r.lng is not None and p.lat is not None:
            ev.distance_from_site_m = round(haversine_m(r.lat, r.lng, p.lat, p.lng), 1)
        db.add(ev)
        db.flush()
        if r.photo_path:
            data = (STORAGE_DIR / r.photo_path).read_bytes()
            doc = Document(project_id=p.id, kind="evidence_media", filename=f"{r.id}-community-photo{Path(r.photo_path).suffix}",
                           mime=r.photo_mime, size=len(data), sha256=r.photo_sha256, storage_path=r.photo_path, uploaded_by=actor.id)
            db.add(doc)
            db.flush()
            db.add(EvidenceFile(evidence_id=ev.id, document_id=doc.id, phash=dhash(data), exif=exif_metadata(data)))
        r.evidence_id = ev.id
        audit(db, actor, "evidence.submitted", "evidence", ev.id, p.id,
              {"kind": "beneficiary_feedback", "milestone_id": body.milestone_id, "source": f"community_report:{r.id}",
               "photo_sha256": r.photo_sha256 or None})
    audit(db, actor, f"community_report.{r.status}", "community_report", r.id, p.id, {"notes": body.notes, "evidence_id": r.evidence_id})
    run_rules(db, p, actor)
    db.commit()
    return _report_dict(db, r, p)


# ---------------------------------------------------------------- printable site sign with QR code

@router.get("/projects/{pid}/site-sign.pdf")
def site_sign(pid: str, request: Request, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    p = get_project_for(db, pid, actor)
    page = db.get(PublicPage, p.id)
    if not page or not page.enabled:
        raise HTTPException(409, "Publish the project's public page first")
    url = f"{_origin(request)}/p/{p.ref}"
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    ink, accent, mute = HexColor("#1d2a33"), HexColor("#c2620a"), HexColor("#5d6b75")
    c.setFillColor(ink)
    c.rect(0, H - 52 * mm, W, 52 * mm, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 30)
    c.drawString(18 * mm, H - 26 * mm, "This project is publicly monitored")
    c.setFont("Helvetica", 14)
    c.drawString(18 * mm, H - 38 * mm, "Scan to see what was paid, what was built, and to report what you see.")
    y = H - 70 * mm
    c.setFillColor(ink)
    c.setFont("Helvetica-Bold", 17)
    for line in _wrap(p.name, 52):
        c.drawString(18 * mm, y, line)
        y -= 8 * mm
    c.setFont("Helvetica", 11.5)
    c.setFillColor(mute)
    facts = [("Reference", p.ref), ("Location", p.location_name), ("Contract value", f"{p.currency} {p.contract_value:,.0f}"),
             ("Contractor", org_name(db, p.contractor_org_id) or "-"), ("Funder", org_name(db, p.funder_org_id) or "-"),
             ("Independent monitor", org_name(db, p.monitor_org_id) or "-"),
             ("Expected completion", p.expected_completion.isoformat() if p.expected_completion else "-")]
    y -= 2 * mm
    for k, v in facts:
        c.setFillColor(mute)
        c.drawString(18 * mm, y, k)
        c.setFillColor(ink)
        c.drawString(62 * mm, y, str(v)[:70])
        y -= 7 * mm
    q = QrCodeWidget(url)
    b = q.getBounds()
    size = 105 * mm
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(q)
    renderPDF.draw(d, c, (W - size) / 2, 52 * mm)
    c.setFillColor(accent)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(W / 2, 45 * mm, url)
    c.setFillColor(mute)
    c.setFont("Helvetica", 10)
    nums = messaging_numbers()
    if nums["whatsapp"] or nums["sms"]:
        how = " or ".join(x for x in (f"WhatsApp {nums['whatsapp']}" if nums["whatsapp"] else "", f"SMS {nums['sms']}" if nums["sms"] else "") if x)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(W / 2, 39.5 * mm, f"No smartphone? Send \"{p.ref} what you saw\" by {how}")
        c.setFillColor(mute)
        c.setFont("Helvetica", 9)
        c.drawCentredString(W / 2, 34 * mm, "Reports can be anonymous. Independent monitors review every report before it is used.")
    else:
        c.drawCentredString(W / 2, 36 * mm, "Reports can be anonymous. Independent monitors review every report before it is used.")
    c.drawCentredString(W / 2, 30 * mm, "FieldProof - Prove what was promised. Verify what was delivered.")
    if p.is_simulated:
        c.setFillColor(accent)
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(W / 2, 14 * mm, "SIMULATED DATA - fictional demonstration project")
    c.showPage()
    c.save()
    audit(db, actor, "site_sign.generated", "project", p.id, p.id, {"url": url})
    db.commit()
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{p.ref}-site-sign.pdf"'})


def _wrap(text: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) + 1 > n:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


# ---------------------------------------------------------------- contractor track record

def track_records(db: Session, projects: list[Project]) -> list[dict]:
    """Per contractor: how much of the value they claimed was confirmed by independent inspection.

    Value-weighted (a milestone's scheduled payment x its completion), so a large structural milestone counts for more
    than site clearance. Only milestones that have both a claim and an independent inspection are counted."""
    by: dict[str, dict] = {}
    for p in projects:
        if not p.contractor_org_id:
            continue
        st = project_state(db, p)
        rec = by.setdefault(p.contractor_org_id, {"org_id": p.contractor_org_id, "name": org_name(db, p.contractor_org_id),
                                                   "projects": [], "claimed_value": 0.0, "confirmed_value": 0.0, "verified_value": 0.0,
                                                   "inspected_milestones": 0, "serious_open": 0, "paid_ahead_of_verified": 0.0,
                                                   "contract_value": 0.0})
        claimed = confirmed = verified = 0.0
        n = 0
        for m in st["milestones"]:
            if m["reported_pct"] <= 0 or m["observed_pct"] is None:
                continue
            n += 1
            pay = m["payment_amount"] or 0
            claimed += pay * m["reported_pct"] / 100
            confirmed += pay * min(m["observed_pct"], m["reported_pct"]) / 100
            verified += pay * min(m["verified_pct"] or 0, m["reported_pct"]) / 100
        serious = db.scalar(select(func.count()).select_from(Discrepancy).where(
            Discrepancy.project_id == p.id, Discrepancy.severity.in_(("high", "critical")),
            Discrepancy.status.in_(("open", "under_investigation", "further_inspection")))) or 0
        rec["projects"].append({"id": p.id, "ref": p.ref, "name": p.name, "is_simulated": p.is_simulated,
                                "claimed_value": round(claimed, 2), "confirmed_value": round(confirmed, 2),
                                "confirmed_pct": round(100 * confirmed / claimed, 0) if claimed else None,
                                "inspected_milestones": n, "serious_open": serious,
                                "paid_ahead_of_verified": st["release_gate"]["paid_ahead_of_verified"]})
        rec["claimed_value"] += claimed
        rec["confirmed_value"] += confirmed
        rec["verified_value"] += verified
        rec["inspected_milestones"] += n
        rec["serious_open"] += serious
        rec["paid_ahead_of_verified"] += st["release_gate"]["paid_ahead_of_verified"]
        rec["contract_value"] += st["finance"]["adjusted_contract_value"] or 0
    out = []
    for rec in by.values():
        pct = round(100 * rec["confirmed_value"] / rec["claimed_value"], 0) if rec["claimed_value"] else None
        if pct is None or rec["inspected_milestones"] < 2:
            band, label = "insufficient", "Too few independent inspections to judge"
        elif pct >= 90:
            band, label = "strong", "Claims consistently confirmed on inspection"
        elif pct >= 70:
            band, label = "mixed", "Claims partly confirmed on inspection"
        else:
            band, label = "weak", "Claims often not confirmed on inspection"
        out.append({**{k: (round(v, 2) if isinstance(v, float) else v) for k, v in rec.items()}, "confirmed_pct": pct,
                    "band": band, "band_label": label})
    return sorted(out, key=lambda r: (r["confirmed_pct"] is None, r["confirmed_pct"] or 0))


@router.get("/contractors")
def contractors(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Track record of every contractor on the projects your organisation can see."""
    o = actor.org_id
    from sqlalchemy import or_
    ps = list(db.scalars(select(Project).where(or_(Project.owner_org_id == o, Project.funder_org_id == o,
                                                   Project.implementer_org_id == o, Project.contractor_org_id == o,
                                                   Project.monitor_org_id == o, Project.assurance_org_id == o))))
    return {"contractors": track_records(db, ps),
            "method": "Confirmed = value of claimed milestone work that an independent field inspection also observed "
                      "(scheduled payment x min(observed, claimed) %), over milestones with both a claim and an inspection. "
                      "A track record, not a finding about any person or firm; based only on projects visible to your organisation."}


# ---------------------------------------------------------------- demo reset

_reset_lock = threading.Lock()
_last_reset = 0.0


@router.post("/demo/reset")
def reset_demo(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Restore the seeded demonstration data, so visitors can try anything. Only on servers with FIELDPROOF_DEMO_RESET=on,
    and only for the fictional .demo accounts."""
    global _last_reset
    if not demo_enabled():
        raise HTTPException(403, "Demo reset is not enabled on this server")
    if not actor.user.email.endswith(".demo"):
        raise HTTPException(403, "Only demonstration accounts can reset the demo")
    db.close()  # release this request's connection before the tables are dropped
    if time.time() - _last_reset < 60:
        raise HTTPException(429, "The demo was reset less than a minute ago")
    if not restore_demo():
        raise HTTPException(409, "A reset is already running")
    return {"ok": True, "message": "Demo data restored. Sign in again."}


def demo_enabled() -> bool:
    return os.environ.get("FIELDPROOF_DEMO_RESET", "").lower() in ("on", "1", "true")


# Shared demo hygiene: several judges/visitors use one live demo. Once someone has changed data and the API has then
# been idle for FIELDPROOF_DEMO_IDLE_MINUTES (default 20), the seeded demo is restored, so the next visitor sees the
# story as published. Keep-alive health pings don't count as activity.
_demo_state = {"dirty": False, "last_activity": time.time()}


def note_activity(changed: bool):
    _demo_state["last_activity"] = time.time()
    if changed:
        _demo_state["dirty"] = True


def autoreset_loop():
    idle = float(os.environ.get("FIELDPROOF_DEMO_IDLE_MINUTES", "20")) * 60
    while True:
        time.sleep(60)
        try:
            if _demo_state["dirty"] and time.time() - _demo_state["last_activity"] > idle:
                log.info("demo idle with changes; restoring the seeded demo")
                restore_demo()
        except Exception:  # noqa: BLE001 - never let the watcher die
            log.exception("automatic demo reset failed")


def restore_demo() -> bool:
    """Drop and reseed the demo database. Returns False if a reset is already running."""
    global _last_reset
    if not _reset_lock.acquire(blocking=False):
        return False
    try:
        from .routes_ops import _scan_lock  # don't drop tables under a running verdict scan
        with _scan_lock:
            engine.dispose()
            Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        for child in STORAGE_DIR.iterdir():
            shutil.rmtree(child, ignore_errors=True) if child.is_dir() else child.unlink(missing_ok=True)
        r = subprocess.run([sys.executable, "seed.py", "--keep"], cwd=BASE_DIR, env=os.environ.copy(), capture_output=True, text=True,
                           timeout=600)
        if r.returncode:
            log.error("demo reseed failed: %s", r.stderr[-2000:])
            raise HTTPException(500, "Reseeding failed; see server logs")
        _last_reset = time.time()
        _demo_state["dirty"] = False
        return True
    finally:
        _reset_lock.release()


# ---------------------------------------------------------------- impact model (simulated)

_impact_cache: dict = {}


@router.get("/public/impact")
def public_impact():
    """The simulated portfolio replay behind the landing page's impact figures (see app/simulate.py)."""
    if not _impact_cache:
        from . import simulate
        r = simulate.run()
        r["sensitivity"] = simulate.sensitivity()
        r["by_share_bad"] = [{"share_bad": s, "return_per_naira_inspected": simulate.run({"share_bad": s})["return_per_naira_inspected"]["mean"]}
                             for s in (0.0, 0.05, 0.12, 0.2, 0.3)]
        _impact_cache.update(r)
    return _impact_cache
