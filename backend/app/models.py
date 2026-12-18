"""Core database entities (PRD §9.3).

Every record carries an organisation context, either directly or through its
project. Record IDs are prefixed (PRJ-, MS-, EV-, ...) so that AI answers and
reports can cite them unambiguously.
"""
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _id(prefix: str):
    return mapped_column(String(20), primary_key=True, default=lambda: new_id(prefix))


# ---------------------------------------------------------------- organisations & users

ORG_TYPES = ("funder", "monitor", "implementer", "contractor", "assurance")
ROLES = ("org_admin", "portfolio_manager", "project_manager", "field_officer", "verifier", "viewer")


class Organisation(Base):
    __tablename__ = "organisations"
    id: Mapped[str] = _id("ORG")
    name: Mapped[str] = mapped_column(String(200), unique=True)
    org_type: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = _id("USR")
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(300))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    memberships: Mapped[list["Membership"]] = relationship(back_populates="user", lazy="selectin")


class Membership(Base):
    __tablename__ = "organisation_members"
    __table_args__ = (UniqueConstraint("user_id", "org_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"))
    role: Mapped[str] = mapped_column(String(30))
    user: Mapped[User] = relationship(back_populates="memberships")
    org: Mapped[Organisation] = relationship(lazy="selectin")


# ---------------------------------------------------------------- projects

LIFECYCLE = (
    "approved", "procurement", "initiated", "in_execution", "physical_verification",
    "financial_reconciliation", "completed_handover", "post_completion",
)
HANDOVER_STATUSES = (
    "not_completed", "completed_awaiting_handover", "handed_over", "operational",
    "partially_operational", "non_operational", "requires_reassessment",
)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = _id("PRJ")
    ref: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # human reference FP-YYYY-NNNN
    owner_org_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"))
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(100), default="")
    funding_ref: Mapped[str] = mapped_column(String(100), default="")
    contract_ref: Mapped[str] = mapped_column(String(100), default="")
    funder_org_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    implementer_org_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    contractor_org_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    monitor_org_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    assurance_org_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="NGN")
    approved_budget: Mapped[float] = mapped_column(Float, default=0)
    contract_value: Mapped[float] = mapped_column(Float, default=0)
    location_name: Mapped[str] = mapped_column(String(300), default="")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    site_radius_m: Mapped[float] = mapped_column(Float, default=300)
    planned_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_scope: Mapped[str] = mapped_column(Text, default="")
    objectives: Mapped[str] = mapped_column(Text, default="")
    expected_beneficiaries: Mapped[str] = mapped_column(Text, default="")
    lifecycle_stage: Mapped[str] = mapped_column(String(40), default="approved")
    handover_status: Mapped[str] = mapped_column(String(40), default="not_completed")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    # "public_record": built from published sources (each cited in `sources`), not from FieldProof's own evidence
    data_source: Mapped[str | None] = mapped_column(String(40), default="")
    sources: Mapped[list | None] = mapped_column(JSON, default=list)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    milestones: Mapped[list["Milestone"]] = relationship(
        back_populates="project", order_by="Milestone.seq", lazy="selectin")


class Milestone(Base):
    __tablename__ = "milestones"
    id: Mapped[str] = _id("MS")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_criteria: Mapped[str] = mapped_column(Text, default="")
    scope_ref: Mapped[str] = mapped_column(String(300), default="")
    deliverables: Mapped[str] = mapped_column(Text, default="")
    required_evidence: Mapped[list] = mapped_column(JSON, default=list)  # list[str]
    weight_pct: Mapped[float] = mapped_column(Float, default=0)  # share of overall physical scope
    payment_amount: Mapped[float] = mapped_column(Float, default=0)  # scheduled payment tied to milestone
    reported_pct: Mapped[float] = mapped_column(Float, default=0)  # latest contractor/implementer claim
    project: Mapped[Project] = relationship(back_populates="milestones")


# ---------------------------------------------------------------- documents & finance

class Document(Base):
    """An uploaded original file. Never overwritten; a new version is a new row."""
    __tablename__ = "documents"
    id: Mapped[str] = _id("DOC")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(50))  # contract, invoice, payment_record, inspection_report, handover_certificate, photo, other
    filename: Mapped[str] = mapped_column(String(300))
    mime: Mapped[str] = mapped_column(String(100), default="application/octet-stream")
    size: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_path: Mapped[str] = mapped_column(String(500))
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    extraction: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # AI-extracted fields, with page refs


FIN_TYPES = ("budget_approval", "contract_award", "payment", "disbursement", "variation_order", "invoice", "completion_certificate")


class FinancialRecord(Base):
    __tablename__ = "financial_records"
    id: Mapped[str] = _id("FIN")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[str | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    record_type: Mapped[str] = mapped_column(String(40))
    amount: Mapped[float] = mapped_column(Float)
    record_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    reference: Mapped[str] = mapped_column(String(100), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    import_method: Mapped[str] = mapped_column(String(20), default="manual")  # manual, csv, document
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- evidence & verification

EVIDENCE_KINDS = ("contractor_report", "field_inspection", "beneficiary_feedback", "document")
EVIDENCE_STATUSES = ("submitted", "under_review", "verified", "rejected", "requires_additional_evidence", "disputed")


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("submitter_id", "client_submission_id"),)
    id: Mapped[str] = _id("EV")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[str | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(40))
    submitter_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    submitter_org_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"))
    client_submission_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # idempotency key for offline sync
    description: Mapped[str] = mapped_column(Text, default="")
    claimed_pct: Mapped[float | None] = mapped_column(Float, nullable=True)  # contractor claim
    observed_pct: Mapped[float | None] = mapped_column(Float, nullable=True)  # field observation
    satisfies: Mapped[list] = mapped_column(JSON, default=list)  # required-evidence items this submission addresses
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # device time (user-entered/extracted)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)  # server time
    distance_from_site_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="submitted")
    ai_observations: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # labelled AI-generated
    consent_recorded: Mapped[bool] = mapped_column(Boolean, default=False)
    files: Mapped[list["EvidenceFile"]] = relationship(lazy="selectin", back_populates="evidence")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"
    id: Mapped[str] = _id("EF")
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    phash: Mapped[str | None] = mapped_column(String(32), nullable=True)  # perceptual hash (images)
    exif: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # extracted metadata, kept separate from user input
    evidence: Mapped[Evidence] = relationship(back_populates="files")
    document: Mapped[Document] = relationship(lazy="selectin")


class VerificationDecision(Base):
    __tablename__ = "verification_decisions"
    id: Mapped[str] = _id("VD")
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), index=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(40))
    checks: Mapped[dict] = mapped_column(JSON, default=dict)  # the six FR-06 checks
    verified_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- discrepancies

DISCREPANCY_CATEGORIES = (
    "location_mismatch", "missing_milestone_evidence", "financial_inconsistency", "progress_mismatch",
    "potential_duplicate_evidence", "quality_concern", "incomplete_handover", "unconfirmed_utilisation",
)
SEVERITIES = ("low", "medium", "high", "critical")
DISCREPANCY_STATUSES = ("open", "under_investigation", "resolved", "dismissed", "further_inspection")


class Discrepancy(Base):
    __tablename__ = "discrepancies"
    id: Mapped[str] = _id("DSC")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[str | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    rule_key: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)  # de-duplication key
    category: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    evidence_refs: Mapped[list] = mapped_column(JSON, default=list)  # record IDs
    detection_method: Mapped[str] = mapped_column(String(60))  # rule:<id>, ai:<capability>, manual
    severity: Mapped[str] = mapped_column(String(20))
    severity_basis: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="open")
    assigned_to: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    resolution_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


# ---------------------------------------------------------------- handover & utilisation

class Handover(Base):
    __tablename__ = "handovers"
    id: Mapped[str] = _id("HO")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    handover_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    receiving_institution: Mapped[str] = mapped_column(String(300), default="")
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class UtilisationCheck(Base):
    __tablename__ = "utilisation_checks"
    id: Mapped[str] = _id("UC")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    check_date: Mapped[date] = mapped_column(Date)
    operational_status: Mapped[str] = mapped_column(String(40))
    observations: Mapped[str] = mapped_column(Text, default="")
    maintenance_issues: Mapped[str] = mapped_column(Text, default="")
    beneficiary_feedback: Mapped[str] = mapped_column(Text, default="")
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- audit & config

class AuditEvent(Base):
    """Append-only, hash-chained history. Each row hashes its content plus the previous hash."""
    __tablename__ = "audit_events"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    actor_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(200), default="system")
    org_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    project_id: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class RuleSetting(Base):
    """Configurable discrepancy thresholds (PRD §10: all thresholds must be configurable)."""
    __tablename__ = "rule_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"))
    key: Mapped[str] = mapped_column(String(60))
    value: Mapped[float] = mapped_column(Float)
    __table_args__ = (UniqueConstraint("org_id", "key"),)


class ReportIssue(Base):
    """Register of issued PDF reports so anyone holding one can check it is genuine and unaltered."""
    __tablename__ = "report_issues"
    id: Mapped[str] = mapped_column(String(30), primary_key=True, default=lambda: f"RPT-{uuid.uuid4().hex[:16].upper()}")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    issued_by: Mapped[str] = mapped_column(String(300), default="")
    pdf_sha256: Mapped[str] = mapped_column(String(64), index=True, default="")
    audit_head: Mapped[str] = mapped_column(String(64), default="")
    audit_events: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


# ---------------------------------------------------------------- public transparency

class PublicPage(Base):
    """Opt-in public page for a project (reached from the QR code on the site sign)."""
    __tablename__ = "public_pages"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    enabled_by: Mapped[str] = mapped_column(String(300), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


COMMUNITY_CATEGORIES = ("no_work", "progress_seen", "poor_quality", "facility_in_use", "facility_not_in_use", "other")
COMMUNITY_STATUSES = ("new", "accepted", "dismissed")


class CommunityReport(Base):
    """Something a member of the public reported from the project's public page.

    It is not evidence on arrival: an independent reviewer accepts it (it then becomes beneficiary-feedback
    evidence, attributed to the reviewer and citing this report) or dismisses it with a reason."""
    __tablename__ = "community_reports"
    id: Mapped[str] = _id("CR")
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    category: Mapped[str] = mapped_column(String(40), default="other")
    message: Mapped[str] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    reporter_name: Mapped[str] = mapped_column(String(200), default="")
    reporter_contact: Mapped[str] = mapped_column(String(200), default="")
    contact_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    photo_sha256: Mapped[str] = mapped_column(String(64), default="")
    photo_path: Mapped[str] = mapped_column(String(500), default="")
    photo_mime: Mapped[str] = mapped_column(String(100), default="")
    source_hash: Mapped[str] = mapped_column(String(64), default="", index=True)  # keyed hash of the sender's IP, for rate limits
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(20), default="new")
    triaged_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    triage_notes: Mapped[str] = mapped_column(Text, default="")
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    channel: Mapped[str | None] = mapped_column(String(20), default="web")  # web | whatsapp | sms


# ---------------------------------------------------------------- alerts

class VerdictState(Base):
    """The last verdict seen for each project, so a change can raise an alert."""
    __tablename__ = "verdict_states"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    tone: Mapped[str] = mapped_column(String(10))
    label: Mapped[str] = mapped_column(String(80))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Alert(Base):
    """A project's verdict changed (e.g. it now needs payments held). Shown in-app and pushed to configured channels."""
    __tablename__ = "alerts"
    id: Mapped[str] = _id("ALR")
    org_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    from_tone: Mapped[str] = mapped_column(String(10), default="")
    to_tone: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    read_by: Mapped[list] = mapped_column(JSON, default=list)
    deliveries: Mapped[list] = mapped_column(JSON, default=list)
