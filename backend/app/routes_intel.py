"""Investigation assistant, audit history and assurance reports (FR-07F, FR-10, NFR-01 audit)."""
import csv
import hashlib
import os
import io
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai
from .analysis import project_state, project_timeline
from .db import get_db
from .models import (AuditEvent, ReportIssue, Discrepancy, Document, Evidence, FinancialRecord, Handover, Project, UtilisationCheck,
                     VerificationDecision)
from .report import build_pdf
from .security import Actor, audit, current_actor, get_project_for, verify_chain
from .serial import (decision_dict, discrepancy_dict, document_dict, evidence_dict, fin_dict, handover_dict,
                     milestone_dict, project_dict, utilisation_dict)

router = APIRouter(prefix="/api")


def gather(db: Session, p: Project) -> dict:
    """Everything known about a project, keyed by record ID. Feeds the assistant and the report."""
    ev = list(db.scalars(select(Evidence).where(Evidence.project_id == p.id).order_by(Evidence.submitted_at)))
    return {
        "project": project_dict(db, p),
        "state": project_state(db, p),
        "milestones": [milestone_dict(m) for m in p.milestones],
        "financial_records": [fin_dict(f) for f in db.scalars(select(FinancialRecord).where(FinancialRecord.project_id == p.id)
                                                              .order_by(FinancialRecord.record_date))],
        "evidence": [evidence_dict(db, e) for e in ev],
        "discrepancies": [discrepancy_dict(db, d) for d in db.scalars(select(Discrepancy).where(Discrepancy.project_id == p.id))],
        "documents": [document_dict(d) for d in db.scalars(select(Document).where(Document.project_id == p.id))],
        "handovers": [handover_dict(db, h) for h in db.scalars(select(Handover).where(Handover.project_id == p.id))],
        "utilisation_checks": [utilisation_dict(db, u) for u in db.scalars(select(UtilisationCheck).where(UtilisationCheck.project_id == p.id))],
    }


def _pick(d: dict, keys) -> dict:
    return {k: d[k] for k in keys if d.get(k) not in (None, "", [], {})}


def _ai_records(rec: dict) -> dict:
    """Compact view for the model (fits small-context / low-TPM tiers): only the fields needed to reason and cite."""
    st, p = rec["state"], rec["project"]
    cut = lambda s, n=160: (s or "")[:n]
    ev = []
    for e in rec["evidence"]:
        ev.append(_pick(e, ("id", "milestone_id", "kind", "submitter_org", "claimed_pct", "observed_pct", "satisfies",
                            "status", "distance_from_site_m"))
                  | {"note": cut(e["description"]), "files": [f["document_id"] for f in e["files"]]}
                  | ({"ai_unverified": cut((e["ai_observations"] or {}).get("summary"), 200)} if (e["ai_observations"] or {}).get("summary") else {})
                  | ({"decisions": [_pick(d, ("id", "reviewer", "decision", "verified_pct", "notes")) for d in e["decisions"]]} if e["decisions"] else {}))
    milestones = [_pick(m, ("id", "seq", "name", "weight_pct", "payment_amount", "paid_amount", "payment_refs", "reported_pct",
                            "observed_pct", "observed_ref", "verified_pct", "verified_ref", "outstanding_evidence"))
                  for m in st["milestones"]]
    return {
        "project": _pick(p, ("id", "ref", "name", "currency", "approved_budget", "contract_value", "location_name", "lat", "lng",
                             "site_radius_m", "funder", "implementer", "contractor", "monitor", "lifecycle_stage", "handover_status",
                             "expected_completion")) | {"approved_scope": cut(p["approved_scope"], 300)},
        "progress": {k: v for k, v in st["progress"].items() if k != "note"},
        "finance": {k: v for k, v in st["finance"].items() if k != "note"},
        "milestones": milestones,
        "payment_release_gate": {k: v for k, v in st["release_gate"].items() if k not in ("milestones", "note")}
        | {"by_milestone": [_pick(r, ("milestone_id", "status", "claimed_value", "verified_value", "paid", "recommended_release",
                                     "paid_ahead_of_verified")) | {"blockers": [b["ref"] for b in r["blockers"]]}
                            for r in st["release_gate"]["milestones"] if r["status"] not in ("not_scheduled", "not_due")]},
        "financial_records": [_pick(f, ("id", "record_type", "amount", "record_date", "milestone_id", "reference", "source_document_id"))
                              for f in rec["financial_records"]],
        "evidence": ev,
        "discrepancies": [_pick(d, ("id", "severity", "status", "category", "milestone_id", "title", "evidence_refs", "assignee"))
                          for d in rec["discrepancies"] if d["status"] != "dismissed"],
        "documents": [_pick(d, ("id", "kind", "filename")) for d in rec["documents"] if d["kind"] != "evidence_media"],
        "handovers": [_pick(h, ("id", "handover_date", "receiving_institution", "document_id", "verified_by")) for h in rec["handovers"]],
        "utilisation_checks": [_pick(u, ("id", "check_date", "operational_status", "observations")) for u in rec["utilisation_checks"]],
        "note": "progress: reported=contractor claims; observed=independent field inspection; verified=human decision only.",
    }


_ID_RE = re.compile(r"\b(?:PRJ|MS|EV|FIN|DOC|VD|DSC|HO|UC|EF)-[0-9A-F]{8}\b")


def _known_ids(records: dict) -> set[str]:
    import json
    return set(_ID_RE.findall(json.dumps(records, default=str)))


def fallback_answer(rec: dict, question: str) -> dict:
    """Deterministic answer built from rules and records, used when Claude is unavailable."""
    st, p = rec["state"], rec["project"]
    q = question.lower()
    cur = p["currency"]
    out = []
    pr, fn = st["progress"], st["finance"]
    out.append({"type": "verified_fact", "record_refs": [p["id"]],
                "text": f"Approved budget {cur} {p['approved_budget']:,.0f}; contract value {cur} {p['contract_value']:,.0f}."})
    pay_ids = [f["id"] for f in rec["financial_records"] if f["record_type"] in ("payment", "disbursement")]
    out.append({"type": "reported_claim", "record_refs": pay_ids,
                "text": f"Recorded disbursements total {cur} {fn['disbursed']:,.0f} ({fn['disbursed_pct_of_contract']}% of the adjusted contract value). "
                        "These are recorded transactions, not independently confirmed bank disbursements."})
    g = st["release_gate"]
    holds = [r for r in g["milestones"] if r["status"] == "hold"]
    if g["paid_ahead_of_verified"] > 0 or holds:
        out.append({"type": "analytical_recommendation", "record_refs": pay_ids + [r["milestone_id"] for r in holds],
                    "text": f"Payment release gate: {cur} {g['paid_ahead_of_verified']:,.0f} has been paid ahead of human-verified work "
                            f"({cur} {g['paid_ahead_of_observed']:,.0f} ahead of independent observation). {len(holds)} milestone payment(s) "
                            f"are on hold; evidence supports releasing {cur} {g['recommended_release']:,.0f} now."})
    claims = [e for e in rec["evidence"] if e["kind"] == "contractor_report"]
    out.append({"type": "reported_claim", "record_refs": [e["id"] for e in claims],
                "text": f"Contractor/implementer reports put overall completion at {pr['reported_pct']}%."})
    inspections = [e for e in rec["evidence"] if e["kind"] == "field_inspection"]
    if inspections:
        out.append({"type": "reported_claim", "record_refs": [e["id"] for e in inspections],
                    "text": f"Independent field inspections observed {pr['observed_pct']}% overall; this is independent of the contractor "
                            f"but only {pr['verified_pct']}% is supported by human verification decisions."})
    vds = [d["id"] for e in rec["evidence"] for d in e["decisions"] if d["decision"] == "verified"]
    if vds:
        out.append({"type": "verified_fact", "record_refs": vds,
                    "text": f"{len(vds)} evidence submission(s) carry a human 'verified' decision."})
    for m in st["milestones"]:
        if m["name"].lower() in q or m["id"].lower() in q or not any(x["name"].lower() in q for x in st["milestones"]):
            if m["reported_pct"] and m["observed_pct"] is not None and m["reported_pct"] - m["observed_pct"] > 0:
                out.append({"type": "reported_claim", "record_refs": [m["id"], m["observed_ref"]],
                            "text": f"'{m['name']}': reported {m['reported_pct']:.0f}% vs observed {m['observed_pct']:.0f}%."})
    for o in st["outstanding_evidence"]:
        out.append({"type": "missing_information", "record_refs": [o["milestone_id"]],
                    "text": f"Missing for '{o['milestone']}': {o['item']}."})
    for d in [d for d in rec["discrepancies"] if d["status"] not in ("resolved", "dismissed")][:6]:
        out.append({"type": "analytical_recommendation", "record_refs": [d["id"], *d["evidence_refs"][:3]],
                    "text": f"Open {d['severity']} discrepancy: {d['title']}. Investigate before the related claim is accepted."})
    out.append({"type": "analytical_recommendation", "record_refs": [],
                "text": "Before the project can be marked verified: obtain the outstanding evidence, have an independent verifier "
                        "review each field inspection, and resolve open discrepancies with documented notes."})
    gap = pr["reported_pct"] - pr["observed_pct"]
    summary = (f"Reported completion is {pr['reported_pct']}% while independent inspection supports {pr['observed_pct']}% "
               f"({pr['verified_pct']}% human-verified); {fn['disbursed_pct_of_contract']}% of the contract value has been disbursed. "
               + (f"The {gap:.0f}-point gap means the completion claim is not yet independently supported." if gap > 0 else ""))
    return {"summary": summary, "statements": out}


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@router.post("/projects/{pid}/assistant")
def ask(pid: str, body: AskIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if actor.role not in ("org_admin", "portfolio_manager", "verifier", "field_officer", "viewer", "project_manager"):
        raise HTTPException(403)
    rec = gather(db, p)
    records = _ai_records(rec)
    engine, error = "rules", None
    if ai.ai_enabled():
        try:
            result = ai.ask_assistant(records, body.question)
            engine = ai.model_label()
        except Exception as e:
            error = str(e)[:300]
            result = fallback_answer(rec, body.question)
    else:
        result = fallback_answer(rec, body.question)
    known = _known_ids(records)
    for s in result["statements"]:
        refs = s.get("record_refs", [])
        s["record_refs"] = [r for r in refs if r in known]
        s["unresolved_refs"] = [r for r in refs if r not in known]
        if not s["record_refs"] and s["type"] in ("verified_fact", "reported_claim"):
            s["type"] = "analytical_recommendation"  # never present an uncited statement as fact
            s["downgraded"] = True
    result.update({"engine": engine, "engine_error": error, "question": body.question, "asked_at": datetime.now().isoformat()})
    audit(db, actor, "assistant.query", "project", p.id, p.id, {"question": body.question, "engine": engine,
                                                                "statements": len(result["statements"])})
    db.commit()
    return result


# ---------------------------------------------------------------- audit

@router.get("/projects/{pid}/audit")
def project_audit(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    rows = db.scalars(select(AuditEvent).where(AuditEvent.project_id == p.id).order_by(AuditEvent.seq.desc()))
    return {"chain": verify_chain(db),
            "events": [{"seq": e.seq, "ts": e.ts.isoformat(), "actor": e.actor_name, "action": e.action,
                        "entity_type": e.entity_type, "entity_id": e.entity_id, "data": e.data, "hash": e.hash,
                        "prev_hash": e.prev_hash} for e in rows]}


@router.get("/audit/verify")
def audit_verify(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    return verify_chain(db)


# ---------------------------------------------------------------- reports

@router.get("/projects/{pid}/timeline")
def timeline(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    return project_timeline(db, get_project_for(db, pid, actor))


@router.get("/projects/{pid}/report.pdf")
def report_pdf(pid: str, request: Request, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    rec = gather(db, p)
    rec["audit"] = [{"seq": e.seq, "ts": e.ts.isoformat(), "actor": e.actor_name, "action": e.action, "entity_id": e.entity_id}
                    for e in db.scalars(select(AuditEvent).where(AuditEvent.project_id == p.id).order_by(AuditEvent.seq))]
    chain = verify_chain(db)
    rec["chain"] = chain
    rec["generated_by"] = f"{actor.user.name} ({actor.org_name})"
    # register the report so a holder can check it later: QR -> public verification page
    issue = ReportIssue(project_id=p.id, issued_by=rec["generated_by"], audit_head=chain.get("head", ""), audit_events=chain.get("checked", 0))
    db.add(issue)
    db.flush()
    origin = os.environ.get("FIELDPROOF_PUBLIC_URL") or request.headers.get("origin") or "http://localhost:3000"
    rec["verification"] = {"id": issue.id, "url": f"{origin.rstrip('/')}/verify?r={issue.id}", "audit_head": issue.audit_head}
    pdf = build_pdf(rec)
    st = rec["state"]
    issue.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
    issue.summary = {"ref": p.ref, "name": p.name, "is_simulated": p.is_simulated, **{k: st["progress"][k] for k in ("reported_pct", "observed_pct", "verified_pct")},
                     "disbursed": st["finance"]["disbursed"], "currency": p.currency,
                     "paid_ahead_of_verified": st["release_gate"]["paid_ahead_of_verified"]}
    audit(db, actor, "report.generated", "project", p.id, p.id,
          {"format": "pdf", "bytes": len(pdf), "report_id": issue.id, "pdf_sha256": issue.pdf_sha256})
    db.commit()
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{p.ref}-assurance-report.pdf"'})


def _issue_public(db: Session, r: ReportIssue) -> dict:
    chain = verify_chain(db)
    anchored = bool(r.audit_head) and db.scalar(select(AuditEvent.seq).where(AuditEvent.hash == r.audit_head)) is not None
    later = db.scalar(select(func.count()).select_from(ReportIssue).where(ReportIssue.project_id == r.project_id,
                                                                         ReportIssue.issued_at > r.issued_at)) or 0
    return {"id": r.id, "issued_at": r.issued_at.isoformat(), "issued_by": r.issued_by, "pdf_sha256": r.pdf_sha256,
            "audit_head": r.audit_head, "audit_events_at_issue": r.audit_events, "summary": r.summary,
            "audit_chain_intact": chain["intact"], "audit_head_still_in_chain": anchored, "later_reports": later}


@router.get("/public/reports/{rid}")
def public_report(rid: str, db: Session = Depends(get_db)):
    r = db.get(ReportIssue, rid)
    if not r or not r.pdf_sha256:
        raise HTTPException(404, "No report with this ID has been issued.")
    return _issue_public(db, r)


class HashIn(BaseModel):
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    report_id: str | None = None


@router.post("/public/reports/check")
def public_check(body: HashIn, db: Session = Depends(get_db)):
    """Check a PDF's SHA-256 (computed in the browser; the file never leaves the device) against issued reports."""
    r = db.scalar(select(ReportIssue).where(ReportIssue.pdf_sha256 == body.sha256.lower()))
    if not r:
        return {"match": False, "expected_report": public_report(body.report_id, db) if body.report_id and db.get(ReportIssue, body.report_id) else None}
    return {"match": True, "report": _issue_public(db, r)}


CSV_KINDS = ("milestones", "financial_records", "evidence", "discrepancies", "decisions")


@router.get("/projects/{pid}/export/{kind}.csv")
def export_csv(pid: str, kind: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    if kind not in CSV_KINDS:
        raise HTTPException(404, f"kind must be one of {CSV_KINDS}")
    st = project_state(db, p)
    if kind == "milestones":
        rows = [{k: m[k] for k in ("id", "seq", "name", "weight_pct", "payment_amount", "paid_amount", "reported_pct",
                                   "observed_pct", "observed_ref", "verified_pct", "verified_ref")}
                | {"outstanding_evidence": "; ".join(m["outstanding_evidence"])} for m in st["milestones"]]
    elif kind == "financial_records":
        rows = [fin_dict(f) for f in db.scalars(select(FinancialRecord).where(FinancialRecord.project_id == p.id))]
    elif kind == "evidence":
        rows = [{k: v for k, v in evidence_dict(db, e, False).items() if k not in ("provenance", "files", "ai_observations")}
                | {"files": "; ".join(f["document_id"] + ":" + f["sha256"] for f in evidence_dict(db, e, False)["files"])}
                for e in db.scalars(select(Evidence).where(Evidence.project_id == p.id))]
    elif kind == "discrepancies":
        rows = [discrepancy_dict(db, d) for d in db.scalars(select(Discrepancy).where(Discrepancy.project_id == p.id))]
    else:
        rows = [decision_dict(db, d) for d in db.scalars(select(VerificationDecision).join(Evidence, Evidence.id == VerificationDecision.evidence_id)
                                                         .where(Evidence.project_id == p.id))]
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: ("; ".join(map(str, v)) if isinstance(v, list) else v) for k, v in r.items()})
    audit(db, actor, "report.exported", "project", p.id, p.id, {"format": "csv", "kind": kind, "rows": len(rows)})
    db.commit()
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{p.ref}-{kind}.csv"'})
