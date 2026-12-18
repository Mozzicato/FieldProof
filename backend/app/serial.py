"""Serialisers: ORM rows -> plain dicts for API responses, AI context and reports."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (Discrepancy, Document, Evidence, FinancialRecord, Handover, Organisation, Project, User,
                     UtilisationCheck, VerificationDecision)


def iso(v):
    return v.isoformat() if v else None


def org_name(db: Session, org_id):
    if not org_id:
        return None
    o = db.get(Organisation, org_id)
    return o.name if o else None


def user_name(db: Session, uid):
    if not uid:
        return None
    u = db.get(User, uid)
    return u.name if u else None


def project_dict(db: Session, p: Project) -> dict:
    return {
        "id": p.id, "ref": p.ref, "name": p.name, "description": p.description, "category": p.category,
        "funding_ref": p.funding_ref, "contract_ref": p.contract_ref,
        "owner_org_id": p.owner_org_id,
        "funder_org_id": p.funder_org_id, "funder": org_name(db, p.funder_org_id),
        "implementer_org_id": p.implementer_org_id, "implementer": org_name(db, p.implementer_org_id),
        "contractor_org_id": p.contractor_org_id, "contractor": org_name(db, p.contractor_org_id),
        "monitor_org_id": p.monitor_org_id, "monitor": org_name(db, p.monitor_org_id),
        "assurance_org_id": p.assurance_org_id, "assurance": org_name(db, p.assurance_org_id),
        "currency": p.currency, "approved_budget": p.approved_budget, "contract_value": p.contract_value,
        "location_name": p.location_name, "lat": p.lat, "lng": p.lng, "site_radius_m": p.site_radius_m,
        "planned_start": iso(p.planned_start), "expected_completion": iso(p.expected_completion),
        "approved_scope": p.approved_scope, "objectives": p.objectives, "expected_beneficiaries": p.expected_beneficiaries,
        "lifecycle_stage": p.lifecycle_stage, "handover_status": p.handover_status, "is_simulated": p.is_simulated,
        "data_source": p.data_source or "", "sources": p.sources or [],
        "created_at": iso(p.created_at),
        "identity": {  # FR-02 project identity
            "project_id": p.id, "ref": p.ref, "funding_ref": p.funding_ref,
            "implementer": org_name(db, p.implementer_org_id), "location": p.location_name,
            "contract_ref": p.contract_ref, "scope": (p.approved_scope or "")[:160],
        },
    }


def milestone_dict(m) -> dict:
    return {
        "id": m.id, "seq": m.seq, "name": m.name, "description": m.description, "due_date": iso(m.due_date),
        "completion_criteria": m.completion_criteria, "scope_ref": m.scope_ref, "deliverables": m.deliverables,
        "required_evidence": m.required_evidence or [], "weight_pct": m.weight_pct, "payment_amount": m.payment_amount,
        "reported_pct": m.reported_pct,
    }


def document_dict(d: Document) -> dict:
    return {"id": d.id, "kind": d.kind, "filename": d.filename, "mime": d.mime, "size": d.size, "sha256": d.sha256,
            "uploaded_by": d.uploaded_by, "uploaded_at": iso(d.uploaded_at), "extraction": d.extraction}


def fin_dict(f: FinancialRecord) -> dict:
    return {"id": f.id, "milestone_id": f.milestone_id, "record_type": f.record_type, "amount": f.amount,
            "record_date": iso(f.record_date), "reference": f.reference, "description": f.description,
            "source_document_id": f.source_document_id, "import_method": f.import_method,
            "created_by": f.created_by, "created_at": iso(f.created_at)}


def evidence_dict(db: Session, e: Evidence, with_decisions: bool = True) -> dict:
    out = {
        "id": e.id, "project_id": e.project_id, "milestone_id": e.milestone_id, "kind": e.kind,
        "submitter_id": e.submitter_id, "submitter": user_name(db, e.submitter_id),
        "submitter_org_id": e.submitter_org_id, "submitter_org": org_name(db, e.submitter_org_id),
        "description": e.description, "claimed_pct": e.claimed_pct, "observed_pct": e.observed_pct,
        "satisfies": e.satisfies or [], "status": e.status, "consent_recorded": e.consent_recorded,
        "provenance": {
            "user_entered": {"lat": e.lat, "lng": e.lng, "gps_accuracy_m": e.gps_accuracy_m, "captured_at": iso(e.captured_at),
                             "description": e.description},
            "server_recorded": {"submitted_at": iso(e.submitted_at), "distance_from_site_m": e.distance_from_site_m},
            "extracted_metadata": [{"file_id": f.id, "document_id": f.document_id, "exif": f.exif, "phash": f.phash} for f in e.files],
            "ai_generated": e.ai_observations,
        },
        "lat": e.lat, "lng": e.lng, "captured_at": iso(e.captured_at), "submitted_at": iso(e.submitted_at),
        "distance_from_site_m": e.distance_from_site_m, "ai_observations": e.ai_observations,
        "files": [{"id": f.id, "document_id": f.document_id, "filename": f.document.filename, "mime": f.document.mime,
                   "sha256": f.document.sha256, "exif": f.exif} for f in e.files],
    }
    if with_decisions:
        out["decisions"] = [decision_dict(db, d) for d in db.scalars(
            select(VerificationDecision).where(VerificationDecision.evidence_id == e.id).order_by(VerificationDecision.created_at))]
    return out


def decision_dict(db: Session, d: VerificationDecision) -> dict:
    return {"id": d.id, "evidence_id": d.evidence_id, "reviewer_id": d.reviewer_id, "reviewer": user_name(db, d.reviewer_id),
            "decision": d.decision, "checks": d.checks, "verified_pct": d.verified_pct, "notes": d.notes,
            "created_at": iso(d.created_at)}


def discrepancy_dict(db: Session, d: Discrepancy) -> dict:
    return {"id": d.id, "project_id": d.project_id, "milestone_id": d.milestone_id, "category": d.category,
            "title": d.title, "description": d.description, "evidence_refs": d.evidence_refs,
            "detection_method": d.detection_method, "severity": d.severity, "severity_basis": d.severity_basis,
            "status": d.status, "assigned_to": d.assigned_to, "assignee": user_name(db, d.assigned_to),
            "resolution_notes": d.resolution_notes, "created_at": iso(d.created_at), "updated_at": iso(d.updated_at)}


def handover_dict(db: Session, h: Handover) -> dict:
    return {"id": h.id, "handover_date": iso(h.handover_date), "receiving_institution": h.receiving_institution,
            "document_id": h.document_id, "notes": h.notes, "verified_by": user_name(db, h.verified_by),
            "recorded_by": user_name(db, h.recorded_by), "created_at": iso(h.created_at)}


def utilisation_dict(db: Session, u: UtilisationCheck) -> dict:
    return {"id": u.id, "check_date": iso(u.check_date), "operational_status": u.operational_status,
            "observations": u.observations, "maintenance_issues": u.maintenance_issues,
            "beneficiary_feedback": u.beneficiary_feedback, "recorded_by": user_name(db, u.recorded_by),
            "created_at": iso(u.created_at)}
