"""Authentication, authorisation and audit logging.

MVP auth uses PBKDF2 password hashes and HMAC-signed bearer tokens so the demo
runs with no external services. The PRD's target (Supabase Auth) can replace
`current_user` without touching the routers.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import BASE_DIR, get_db
from .models import AuditEvent, Membership, Project, User

_SECRET_FILE = BASE_DIR / ".secret_key"
if os.environ.get("FIELDPROOF_SECRET"):
    SECRET = os.environ["FIELDPROOF_SECRET"].encode()
else:
    if not _SECRET_FILE.exists():
        _SECRET_FILE.write_text(secrets.token_hex(32))
    SECRET = _SECRET_FILE.read_text().strip().encode()

TOKEN_TTL = 60 * 60 * 12


def hash_password(pw: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 240_000)
    return f"pbkdf2${salt}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 240_000)
    return hmac.compare_digest(dk.hex(), digest)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def issue_token(user_id: str, org_id: str) -> str:
    payload = _b64(json.dumps({"u": user_id, "o": org_id, "exp": int(time.time()) + TOKEN_TTL}).encode())
    sig = _b64(hmac.new(SECRET, payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def read_token(token: str) -> dict:
    try:
        payload, sig = token.split(".")
    except ValueError:
        raise HTTPException(401, "Malformed token")
    expected = _b64(hmac.new(SECRET, payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(401, "Invalid token")
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if data["exp"] < time.time():
        raise HTTPException(401, "Session expired")
    return data


@dataclass
class Actor:
    user: User
    org_id: str
    org_name: str
    org_type: str
    role: str

    @property
    def id(self) -> str:
        return self.user.id


def current_actor(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Actor:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Not authenticated")
    data = read_token(authorization[7:])
    user = db.get(User, data["u"])
    if not user or not user.active:
        raise HTTPException(401, "User inactive")
    m = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.org_id == data["o"]))
    if not m:
        raise HTTPException(403, "No membership in this organisation")
    return Actor(user=user, org_id=m.org_id, org_name=m.org.name, org_type=m.org.org_type, role=m.role)


def require_roles(*roles: str):
    def dep(actor: Actor = Depends(current_actor)) -> Actor:
        if actor.role not in roles:
            raise HTTPException(403, f"Role '{actor.role}' cannot perform this action (requires: {', '.join(roles)})")
        return actor
    return dep


def project_org_ids(p: Project) -> set[str]:
    return {o for o in (p.owner_org_id, p.funder_org_id, p.implementer_org_id, p.contractor_org_id, p.monitor_org_id, p.assurance_org_id) if o}


def get_project_for(db: Session, project_id: str, actor: Actor) -> Project:
    """Project-level access: only organisations attached to the project can see it."""
    p = db.get(Project, project_id)
    if not p or actor.org_id not in project_org_ids(p):
        raise HTTPException(404, "Project not found")
    return p


# ---------------------------------------------------------------- audit

GENESIS = "0" * 64


def _event_hash(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()


def audit(db: Session, actor: Actor | None, action: str, entity_type: str, entity_id: str,
          project_id: str | None = None, data: dict | None = None) -> AuditEvent:
    last = db.scalar(select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(1))
    prev = last.hash if last else GENESIS
    ev = AuditEvent(
        actor_id=actor.id if actor else None,
        actor_name=f"{actor.user.name} ({actor.role}, {actor.org_name})" if actor else "system",
        org_id=actor.org_id if actor else None,
        project_id=project_id, action=action, entity_type=entity_type, entity_id=entity_id,
        data=json.loads(json.dumps(data or {}, default=str)), prev_hash=prev, hash="",
    )
    ev.hash = _event_hash(prev, _hash_body(ev))
    db.add(ev)
    db.flush()
    return ev


def _hash_body(ev: AuditEvent) -> dict:
    return {"actor": ev.actor_id, "org": ev.org_id, "project": ev.project_id, "action": ev.action,
            "entity_type": ev.entity_type, "entity_id": ev.entity_id, "data": ev.data}


def verify_chain(db: Session) -> dict:
    prev = GENESIS
    n = 0
    for ev in db.scalars(select(AuditEvent).order_by(AuditEvent.seq)):
        if ev.prev_hash != prev or ev.hash != _event_hash(prev, _hash_body(ev)):
            return {"intact": False, "broken_at_seq": ev.seq, "checked": n}
        prev = ev.hash
        n += 1
    return {"intact": True, "checked": n, "head": prev}
