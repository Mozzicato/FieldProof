"""Organisations, users, projects, milestones, documents and financial records (FR-01..FR-04)."""
import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import ai
from .analysis import DEFAULT_RULES, RULE_DESCRIPTIONS, payment_cap, project_state, rules_for, run_rules
from .db import get_db
from .models import (FIN_TYPES, ORG_TYPES, ROLES, AuditEvent, Discrepancy, Document, FinancialRecord, Membership,
                     Milestone, Organisation, Project, RuleSetting, User)
from .security import (Actor, audit, current_actor, get_project_for, hash_password, issue_token, require_roles,
                       verify_password)
from .serial import document_dict, fin_dict, milestone_dict, project_dict
from .storage import file_path, store_file

router = APIRouter(prefix="/api")

MANAGERS = ("org_admin", "portfolio_manager")
EDITORS = ("org_admin", "portfolio_manager", "project_manager")


# ---------------------------------------------------------------- auth

class RegisterIn(BaseModel):
    org_name: str = Field(min_length=2)
    org_type: str
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class LoginIn(BaseModel):
    email: str
    password: str
    org_id: str | None = None


def _session(user: User, m: Membership) -> dict:
    return {"token": issue_token(user.id, m.org_id), "user": {"id": user.id, "name": user.name, "email": user.email},
            "org": {"id": m.org_id, "name": m.org.name, "type": m.org.org_type}, "role": m.role,
            "memberships": [{"org_id": x.org_id, "org_name": x.org.name, "role": x.role} for x in user.memberships]}


@router.post("/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if body.org_type not in ORG_TYPES:
        raise HTTPException(400, f"org_type must be one of {ORG_TYPES}")
    email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    if db.scalar(select(Organisation).where(Organisation.name == body.org_name)):
        raise HTTPException(409, "Organisation name already registered")
    org = Organisation(name=body.org_name, org_type=body.org_type)
    user = User(email=email, name=body.name, password_hash=hash_password(body.password))
    db.add_all([org, user])
    db.flush()
    m = Membership(user_id=user.id, org_id=org.id, role="org_admin")
    db.add(m)
    db.flush()
    db.refresh(user)
    actor = Actor(user=user, org_id=org.id, org_name=org.name, org_type=org.org_type, role="org_admin")
    audit(db, actor, "organisation.registered", "organisation", org.id, data={"name": org.name, "type": org.org_type})
    db.commit()
    db.refresh(user)
    return _session(user, m)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash) or not user.active:
        raise HTTPException(401, "Invalid email or password")
    ms = user.memberships
    if not ms:
        raise HTTPException(403, "User has no organisation")
    m = next((x for x in ms if x.org_id == body.org_id), ms[0])
    return _session(user, m)


@router.get("/auth/me")
def me(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    m = db.scalar(select(Membership).where(Membership.user_id == actor.id, Membership.org_id == actor.org_id))
    s = _session(actor.user, m)
    s.pop("token")
    s["ai_enabled"] = ai.ai_enabled()
    return s


# ---------------------------------------------------------------- organisations & users

@router.get("/organisations")
def list_orgs(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    return [{"id": o.id, "name": o.name, "type": o.org_type} for o in db.scalars(select(Organisation).order_by(Organisation.name))]


class InviteIn(BaseModel):
    name: str
    email: str
    role: str
    temp_password: str = Field(min_length=8)


@router.get("/organisation/members")
def list_members(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    rows = db.scalars(select(Membership).where(Membership.org_id == actor.org_id))
    return [{"user_id": m.user_id, "name": m.user.name, "email": m.user.email, "role": m.role, "active": m.user.active} for m in rows]


@router.post("/organisation/members")
def invite_member(body: InviteIn, actor: Actor = Depends(require_roles("org_admin")), db: Session = Depends(get_db)):
    if body.role not in ROLES:
        raise HTTPException(400, f"role must be one of {ROLES}")
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(email=email, name=body.name, password_hash=hash_password(body.temp_password))
        db.add(user)
        db.flush()
    if db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.org_id == actor.org_id)):
        raise HTTPException(409, "Already a member")
    db.add(Membership(user_id=user.id, org_id=actor.org_id, role=body.role))
    audit(db, actor, "member.invited", "user", user.id, data={"email": email, "role": body.role})
    db.commit()
    return {"user_id": user.id, "email": email, "role": body.role}


@router.get("/organisation/activity")
def org_activity(actor: Actor = Depends(require_roles("org_admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditEvent).where(AuditEvent.org_id == actor.org_id).order_by(AuditEvent.seq.desc()).limit(200))
    return [{"seq": e.seq, "ts": e.ts.isoformat(), "actor": e.actor_name, "action": e.action, "entity_type": e.entity_type,
             "entity_id": e.entity_id, "project_id": e.project_id, "data": e.data} for e in rows]


# ---------------------------------------------------------------- rules

@router.get("/rules")
def get_rules(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    return {"values": rules_for(db, actor.org_id), "defaults": DEFAULT_RULES, "rules": RULE_DESCRIPTIONS}


@router.put("/rules")
def set_rules(body: dict[str, float], actor: Actor = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    for k, v in body.items():
        if k not in DEFAULT_RULES:
            raise HTTPException(400, f"Unknown rule setting {k}")
        r = db.scalar(select(RuleSetting).where(RuleSetting.org_id == actor.org_id, RuleSetting.key == k))
        if r:
            r.value = v
        else:
            db.add(RuleSetting(org_id=actor.org_id, key=k, value=v))
    audit(db, actor, "rules.updated", "organisation", actor.org_id, data=body)
    db.commit()
    return rules_for(db, actor.org_id)


# ---------------------------------------------------------------- projects

class ProjectIn(BaseModel):
    name: str = Field(min_length=3)
    description: str = ""
    category: str = ""
    funding_ref: str = ""
    contract_ref: str = ""
    funder_org_id: str | None = None
    implementer_org_id: str | None = None
    contractor_org_id: str | None = None
    monitor_org_id: str | None = None
    assurance_org_id: str | None = None
    currency: str = "NGN"
    approved_budget: float = 0
    contract_value: float = 0
    location_name: str = ""
    lat: float | None = None
    lng: float | None = None
    site_radius_m: float = 300
    planned_start: date | None = None
    expected_completion: date | None = None
    approved_scope: str = ""
    objectives: str = ""
    expected_beneficiaries: str = ""
    lifecycle_stage: str = "approved"
    handover_status: str = "not_completed"
    is_simulated: bool = False
    data_source: str = ""
    sources: list[dict] = []


def _next_ref(db: Session) -> str:
    year = datetime.now().year
    n = db.scalar(select(func.count()).select_from(Project)) or 0
    while True:
        n += 1
        ref = f"FP-{year}-{n:04d}"
        if not db.scalar(select(Project).where(Project.ref == ref)):
            return ref


@router.post("/projects")
def create_project(body: ProjectIn, actor: Actor = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    # Project identity: refuse obvious collisions so evidence cannot be attached to the wrong project.
    clash = db.scalar(select(Project).where(func.lower(Project.name) == body.name.lower(),
                                            Project.location_name == body.location_name,
                                            Project.contract_ref == body.contract_ref))
    if clash:
        raise HTTPException(409, f"A project with the same name, location and contract reference exists ({clash.ref})")
    data = body.model_dump()
    if not data["funder_org_id"] and actor.org_type == "funder":
        data["funder_org_id"] = actor.org_id
    p = Project(ref=_next_ref(db), owner_org_id=actor.org_id, created_by=actor.id, **data)
    db.add(p)
    db.flush()
    audit(db, actor, "project.created", "project", p.id, p.id, {"ref": p.ref, "name": p.name})
    db.commit()
    return project_dict(db, p)


def _visible_projects(db: Session, actor: Actor):
    o = actor.org_id
    return db.scalars(select(Project).where(or_(Project.owner_org_id == o, Project.funder_org_id == o,
                                                Project.implementer_org_id == o, Project.contractor_org_id == o,
                                                Project.monitor_org_id == o, Project.assurance_org_id == o)).order_by(Project.created_at.desc()))


@router.get("/projects")
def list_projects(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    out = []
    for p in _visible_projects(db, actor):
        st = project_state(db, p)
        d = project_dict(db, p)
        d["progress"] = st["progress"]
        d["finance"] = {k: st["finance"][k] for k in ("disbursed", "disbursed_pct_of_contract", "adjusted_contract_value")}
        d["measures"] = st["measures"]
        d["verdict"] = st["verdict"]
        d["gate"] = {k: st["release_gate"][k] for k in ("paid_ahead_of_verified", "paid_ahead_of_observed", "recommended_release", "held_claims")}
        d["gate"]["holds"] = sum(1 for r in st["release_gate"]["milestones"] if r["status"] == "hold")
        out.append(d)
    return out


@router.get("/projects/{pid}")
def get_project(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    d = project_dict(db, p)
    d["state"] = project_state(db, p)
    d["milestones"] = [milestone_dict(m) for m in p.milestones]
    d["your_relationship"] = [k for k, v in {"owner": p.owner_org_id, "funder": p.funder_org_id,
                                             "implementer": p.implementer_org_id, "contractor": p.contractor_org_id,
                                             "monitor": p.monitor_org_id, "assurance": p.assurance_org_id}.items() if v == actor.org_id]
    return d


@router.patch("/projects/{pid}")
def update_project(pid: str, body: dict, actor: Actor = Depends(require_roles(*EDITORS)), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    allowed = set(ProjectIn.model_fields) - {"is_simulated"}
    if actor.role == "project_manager":  # implementers cannot change funded scope/budget
        allowed -= {"approved_budget", "contract_value", "approved_scope", "funder_org_id", "monitor_org_id", "contractor_org_id", "assurance_org_id"}
    changes = {}
    for k, v in body.items():
        if k not in allowed:
            raise HTTPException(403, f"Field '{k}' cannot be changed by your role")
        if k in ("planned_start", "expected_completion") and v:
            v = date.fromisoformat(v)
        old = getattr(p, k)
        if old != v:
            changes[k] = {"from": old, "to": v}
            setattr(p, k, v)
    audit(db, actor, "project.updated", "project", p.id, p.id, changes)
    run_rules(db, p, actor)
    db.commit()
    return project_dict(db, p)


# ---------------------------------------------------------------- milestones

class MilestoneIn(BaseModel):
    name: str
    description: str = ""
    due_date: date | None = None
    completion_criteria: str = ""
    scope_ref: str = ""
    deliverables: str = ""
    required_evidence: list[str] = []
    weight_pct: float = 0
    payment_amount: float = 0


@router.post("/projects/{pid}/milestones")
def add_milestone(pid: str, body: MilestoneIn, actor: Actor = Depends(require_roles(*EDITORS)), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    seq = (max((m.seq for m in p.milestones), default=0)) + 1
    m = Milestone(project_id=p.id, seq=seq, **body.model_dump())
    db.add(m)
    db.flush()
    audit(db, actor, "milestone.created", "milestone", m.id, p.id, body.model_dump())
    db.commit()
    return milestone_dict(m)


@router.patch("/milestones/{mid}")
def update_milestone(mid: str, body: dict, actor: Actor = Depends(require_roles(*EDITORS)), db: Session = Depends(get_db)):
    m = db.get(Milestone, mid)
    if not m:
        raise HTTPException(404)
    p = get_project_for(db, m.project_id, actor)
    if "reported_pct" in body:
        raise HTTPException(400, "Reported completion is set by submitting a progress report, so it stays attributable")
    changes = {}
    for k, v in body.items():
        if k not in MilestoneIn.model_fields:
            raise HTTPException(400, f"Unknown field {k}")
        if k == "due_date" and v:
            v = date.fromisoformat(v)
        changes[k] = {"from": getattr(m, k), "to": v}
        setattr(m, k, v)
    audit(db, actor, "milestone.updated", "milestone", m.id, p.id, changes)
    run_rules(db, p, actor)
    db.commit()
    return milestone_dict(m)


# ---------------------------------------------------------------- documents

@router.post("/projects/{pid}/documents")
async def upload_document(pid: str, kind: str = Form("other"), file: UploadFile = File(...),
                          actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    if actor.role == "viewer":
        raise HTTPException(403, "Viewers cannot upload")
    p = get_project_for(db, pid, actor)
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    doc = store_file(db, p.id, kind, file.filename or "upload", file.content_type or "", data, actor.id)
    audit(db, actor, "document.uploaded", "document", doc.id, p.id,
          {"kind": kind, "filename": doc.filename, "sha256": doc.sha256, "size": doc.size})
    db.commit()
    return document_dict(doc)


@router.get("/projects/{pid}/documents")
def list_documents(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    return [document_dict(d) for d in db.scalars(select(Document).where(Document.project_id == p.id).order_by(Document.uploaded_at.desc()))]


@router.get("/documents/{did}/file")
def download_document(did: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    d = db.get(Document, did)
    if not d:
        raise HTTPException(404)
    get_project_for(db, d.project_id, actor)
    return FileResponse(file_path(d), media_type=d.mime, filename=d.filename)


@router.post("/documents/{did}/extract")
def extract_document(did: str, actor: Actor = Depends(require_roles(*EDITORS, "verifier")), db: Session = Depends(get_db)):
    d = db.get(Document, did)
    if not d:
        raise HTTPException(404)
    p = get_project_for(db, d.project_id, actor)
    try:
        result = ai.extract_document(d)
    except Exception as e:
        raise HTTPException(503, f"AI extraction unavailable: {e}")
    result["_label"] = "AI-generated extraction. Values must be confirmed by a person before they become records."
    result["_model"] = ai.model_label()
    d.extraction = result
    audit(db, actor, "document.extracted", "document", d.id, p.id, {"fields": len(result.get("fields", [])),
                                                                    "suggestions": len(result.get("suggested_financial_records", []))})
    db.commit()
    return result


# ---------------------------------------------------------------- financial records

class FinIn(BaseModel):
    record_type: str
    amount: float
    record_date: date | None = None
    reference: str = ""
    description: str = ""
    milestone_id: str | None = None
    source_document_id: str | None = None
    import_method: str = "manual"


def _add_fin(db: Session, p: Project, actor: Actor, body: FinIn) -> FinancialRecord:
    if body.record_type not in FIN_TYPES:
        raise HTTPException(400, f"record_type must be one of {FIN_TYPES}")
    if body.milestone_id and body.milestone_id not in {m.id for m in p.milestones}:
        raise HTTPException(400, f"Milestone {body.milestone_id} does not belong to this project")
    if body.source_document_id:
        doc = db.get(Document, body.source_document_id)
        if not doc or doc.project_id != p.id:
            raise HTTPException(400, "Source document does not belong to this project")
    f = FinancialRecord(project_id=p.id, created_by=actor.id, **body.model_dump())
    db.add(f)
    db.flush()
    audit(db, actor, "financial_record.created", "financial_record", f.id, p.id, body.model_dump())
    return f


class PaymentIn(FinIn):
    override_reason: str = ""  # required to record a payment above the evidence-backed amount


@router.post("/projects/{pid}/financial-records")
def add_financial(pid: str, body: PaymentIn, actor: Actor = Depends(require_roles(*EDITORS)), db: Session = Depends(get_db)):
    """Manual record entry. Payments pass through the release gate: above the evidence-backed amount
    they need a written override reason, which is kept in the audit trail."""
    p = get_project_for(db, pid, actor)
    reason = body.override_reason.strip()
    fin = FinIn(**body.model_dump(exclude={"override_reason"}))
    if fin.record_type in ("payment", "disbursement"):
        cap = payment_cap(project_state(db, p), fin.milestone_id)
        if cap is not None and fin.amount > cap + 0.5:
            if not reason:
                raise HTTPException(409, {"code": "payment_gate", "cap": cap, "amount": fin.amount,
                                          "message": (f"Evidence supports releasing at most {cap:,.0f} {p.currency} against this milestone"
                                                      if fin.milestone_id else "Payments not linked to a milestone are not evidence-backed")
                                                     + ". Give an override reason to record it anyway; the override is audited."})
            audit(db, actor, "payment.gate_override", "project", p.id, p.id,
                  {"amount": fin.amount, "evidence_backed_cap": cap, "milestone_id": fin.milestone_id, "reason": reason})
    f = _add_fin(db, p, actor, fin)
    run_rules(db, p, actor)
    db.commit()
    return fin_dict(f)


@router.get("/projects/{pid}/financial-records")
def list_financial(pid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    p = get_project_for(db, pid, actor)
    return [fin_dict(f) for f in db.scalars(select(FinancialRecord).where(FinancialRecord.project_id == p.id)
                                            .order_by(FinancialRecord.record_date, FinancialRecord.created_at))]


@router.post("/projects/{pid}/financial-records/import")
async def import_financial(pid: str, file: UploadFile = File(...), actor: Actor = Depends(require_roles(*EDITORS)),
                           db: Session = Depends(get_db)):
    """CSV or Excel import. Columns: record_type, amount, record_date, reference, description, milestone (seq or ID)."""
    p = get_project_for(db, pid, actor)
    raw = await file.read()
    name = (file.filename or "").lower()
    doc = store_file(db, p.id, "financial_import", file.filename or "import", file.content_type or "", raw, actor.id)
    if name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        header = [str(h or "").strip().lower() for h in next(it)]
        rows = [dict(zip(header, r)) for r in it if any(c is not None for c in r)]
        method = "excel"
    else:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in rows]
        method = "csv"
    by_seq = {str(m.seq): m.id for m in p.milestones}
    ids = {m.id for m in p.milestones}
    created, errors = [], []
    for i, r in enumerate(rows, start=2):
        try:
            ms = str(r.get("milestone") or "").strip()
            mid = ms if ms in ids else by_seq.get(ms.split(".")[0]) if ms else None
            rd = r.get("record_date")
            if isinstance(rd, datetime):
                rd = rd.date()
            elif rd:
                rd = date.fromisoformat(str(rd).strip()[:10])
            body = FinIn(record_type=str(r["record_type"]).strip(), amount=float(str(r["amount"]).replace(",", "")),
                         record_date=rd or None, reference=str(r.get("reference") or ""),
                         description=str(r.get("description") or ""), milestone_id=mid,
                         source_document_id=doc.id, import_method=method)
            created.append(fin_dict(_add_fin(db, p, actor, body)))
        except HTTPException as e:
            errors.append({"row": i, "error": e.detail})
        except Exception as e:
            errors.append({"row": i, "error": str(e)})
    run_rules(db, p, actor)
    db.commit()
    return {"created": created, "errors": errors, "source_document_id": doc.id}


# ---------------------------------------------------------------- public demo summary (simulated projects only)

@router.get("/public/demo")
def public_demo(db: Session = Depends(get_db)):
    """Unauthenticated headline figures for the landing page. Only projects flagged as simulated are exposed."""
    out = []
    for p in db.scalars(select(Project).where(Project.is_simulated.is_(True)).order_by(Project.created_at)):
        st = project_state(db, p)
        g = st["release_gate"]
        out.append({"ref": p.ref, "name": p.name, "location": p.location_name, "currency": p.currency,
                    "contract_value": st["finance"]["adjusted_contract_value"], "disbursed": st["finance"]["disbursed"],
                    "disbursed_pct": st["finance"]["disbursed_pct_of_contract"], **st["progress"],
                    "open_discrepancies": st["measures"]["evidence_consistency"]["open_discrepancies"],
                    "paid_ahead_of_verified": g["paid_ahead_of_verified"], "paid_ahead_of_observed": g["paid_ahead_of_observed"],
                    "holds": sum(1 for r in g["milestones"] if r["status"] == "hold")})
    return {"projects": out}
