"""Operations around the verdict: alerts when a project's call changes, community reports by WhatsApp/SMS,
and the one-page payment decision memo an approver signs."""
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import smtplib
import threading
import time
import urllib.parse
import urllib.request
from email.message import EmailMessage
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .analysis import project_state
from .db import STORAGE_DIR, SessionLocal, get_db
from .models import Alert, CommunityReport, Discrepancy, Membership, Project, ReportIssue, User, VerdictState
from .report import build_memo
from .routes_public import _limit, _public_project
from .security import SECRET, Actor, audit, current_actor, get_project_for, verify_chain
from .storage import is_image

log = logging.getLogger("fieldproof.ops")
router = APIRouter(prefix="/api")
MANAGERS = ("org_admin", "portfolio_manager")


def naira(v: float | None, cur: str = "NGN") -> str:
    sym = "₦" if cur == "NGN" else f"{cur} "
    if v is None:
        return "—"
    return f"{sym}{v / 1e6:.1f}m" if abs(v) >= 1e6 else f"{sym}{v:,.0f}"


# ---------------------------------------------------------------- alerts

def _channels() -> dict:
    e = os.environ.get
    return {"in_app": True,
            "email": bool(e("SMTP_HOST") and e("ALERT_EMAIL_FROM")),
            "whatsapp": bool(e("TWILIO_ACCOUNT_SID") and e("TWILIO_AUTH_TOKEN") and e("TWILIO_WHATSAPP_FROM") and e("FIELDPROOF_ALERT_WHATSAPP_TO")),
            "webhook": bool(e("FIELDPROOF_ALERT_WEBHOOK"))}


def _alert_text(p: Project, v: dict, prev_label: str) -> tuple[str, str]:
    cur = p.currency
    if v["tone"] == "stop":
        body = (f"{naira(v['paid_ahead_of_verified'], cur)} has been paid for work nobody independent has confirmed; "
                f"{v['holds']} milestone payment{'s' if v['holds'] != 1 else ''} on hold.")
    elif v["tone"] == "check":
        parts = [f"{v['holds']} payment{'s' if v['holds'] != 1 else ''} on hold" if v["holds"] else "",
                 f"{v['serious']} serious issue{'s' if v['serious'] != 1 else ''} open" if v["serious"] else "",
                 f"{v['stale']} inspection{'s' if v['stale'] != 1 else ''} out of date" if v["stale"] else ""]
        body = ("; ".join(x for x in parts if x) or "An independent inspection is needed before payments.") + "."
    else:
        body = (f"The evidence now supports payments. {naira(v['recommended_release'], cur)} can be released for verified work."
                if v["recommended_release"] else "The evidence now supports the payments made.")
    if prev_label:
        body += f" Previously: {prev_label}."
    return f"{p.ref} · {v['label']}", body


_scan_lock = threading.Lock()


def scan(db: Session) -> list[Alert]:
    """Compare each project's verdict with the last one seen; raise an alert for each change (and for a new project
    that starts out needing payments held)."""
    created: list[Alert] = []
    with _scan_lock:
        for p in db.scalars(select(Project)):
            v = project_state(db, p)["verdict"]
            seen = db.get(VerdictState, p.id)
            if seen and seen.tone == v["tone"] and seen.label == v["label"]:
                continue
            raise_it = (seen is not None and seen.tone != v["tone"]) or (seen is None and v["tone"] == "stop")
            prev_label = seen.label if seen else ""
            prev_tone = seen.tone if seen else ""
            if seen:
                seen.tone, seen.label = v["tone"], v["label"]
            else:
                db.add(VerdictState(project_id=p.id, tone=v["tone"], label=v["label"]))
            if not raise_it:
                continue
            title, body = _alert_text(p, v, prev_label)
            ch = _channels()
            for org in {o for o in (p.owner_org_id, p.funder_org_id) if o}:
                a = Alert(org_id=org, project_id=p.id, from_tone=prev_tone, to_tone=v["tone"], title=title, body=body,
                          deliveries=[{"channel": "in_app", "status": "delivered"}]
                          + [{"channel": k, "status": "sending"} for k in ("email", "whatsapp", "webhook") if ch[k]])
                db.add(a)
                created.append(a)
            audit(db, None, "alert.raised", "project", p.id, p.id, {"from": prev_tone or None, "to": v["tone"], "label": v["label"]})
        db.commit()
    for a in created:
        if len(a.deliveries) > 1:
            threading.Thread(target=_deliver, args=(a.id,), daemon=True).start()
    return created


_pending = threading.Event()


def _scan_worker():
    while True:
        _pending.wait()
        time.sleep(0.4)  # coalesce bursts of writes into one scan
        _pending.clear()
        try:
            with SessionLocal() as s:
                scan(s)
        except Exception as e:  # never let a scan failure affect requests
            log.warning("verdict scan failed: %s", e)


_worker_started = threading.Lock()
_worker: threading.Thread | None = None


def schedule_scan():
    global _worker
    if os.environ.get("FIELDPROOF_ALERT_SCAN", "on").lower() == "off":
        return
    with _worker_started:
        if _worker is None:
            _worker = threading.Thread(target=_scan_worker, daemon=True)
            _worker.start()
    _pending.set()


def _post(url: str, data: bytes, headers: dict) -> int:
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def _deliver(alert_id: str):
    e = os.environ.get
    with SessionLocal() as db:
        a = db.get(Alert, alert_id)
        if not a:
            return
        p = db.get(Project, a.project_id)
        link = f"{(e('FIELDPROOF_PUBLIC_URL') or '').rstrip('/')}/projects/{p.id}"
        text = f"{a.title}\n{a.body}\n{link}"
        out = []
        for d in a.deliveries:
            ch, res = d["channel"], dict(d)
            try:
                if ch == "webhook":
                    _post(e("FIELDPROOF_ALERT_WEBHOOK"), json.dumps({"text": text, "alert": {
                        "id": a.id, "project": p.ref, "tone": a.to_tone, "title": a.title, "body": a.body, "link": link}}).encode(),
                          {"Content-Type": "application/json"})
                    res["status"] = "sent"
                elif ch == "whatsapp":
                    sid, tok = e("TWILIO_ACCOUNT_SID"), e("TWILIO_AUTH_TOKEN")
                    auth = base64.b64encode(f"{sid}:{tok}".encode()).decode()
                    for to in [x.strip() for x in e("FIELDPROOF_ALERT_WHATSAPP_TO", "").split(",") if x.strip()]:
                        _post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                              urllib.parse.urlencode({"From": e("TWILIO_WHATSAPP_FROM"), "To": to if to.startswith("whatsapp:") else f"whatsapp:{to}",
                                                      "Body": text}).encode(),
                              {"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"})
                    res["status"] = "sent"
                elif ch == "email":
                    to = [u.email for u, m in db.execute(select(User, Membership).join(Membership, Membership.user_id == User.id)
                                                         .where(Membership.org_id == a.org_id, Membership.role.in_(MANAGERS)))]
                    msg = EmailMessage()
                    msg["Subject"], msg["From"], msg["To"] = f"FieldProof alert: {a.title}", e("ALERT_EMAIL_FROM"), ", ".join(to)
                    msg.set_content(text)
                    with smtplib.SMTP(e("SMTP_HOST"), int(e("SMTP_PORT", "587")), timeout=15) as s:
                        s.starttls()
                        if e("SMTP_USER"):
                            s.login(e("SMTP_USER"), e("SMTP_PASSWORD", ""))
                        s.send_message(msg)
                    res["status"], res["detail"] = "sent", f"{len(to)} recipient(s)"
            except Exception as ex:
                res["status"], res["detail"] = "failed", str(ex)[:200]
            out.append(res)
        a.deliveries = out
        db.commit()


def _alert_dict(db: Session, a: Alert, uid: str) -> dict:
    p = db.get(Project, a.project_id)
    return {"id": a.id, "project_id": p.id, "project_ref": p.ref, "project_name": p.name, "tone": a.to_tone, "from_tone": a.from_tone,
            "title": a.title, "body": a.body, "created_at": a.created_at.isoformat(), "unread": uid not in (a.read_by or []),
            "deliveries": a.deliveries}


@router.get("/alerts")
def list_alerts(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    scan(db)  # make sure the list reflects the latest state, even before the background check has run
    rows = db.scalars(select(Alert).where(Alert.org_id == actor.org_id).order_by(Alert.created_at.desc()).limit(50)).all()
    items = [_alert_dict(db, a, actor.user.id) for a in rows]
    return {"alerts": items, "unread": sum(1 for x in items if x["unread"]), "channels": _channels()}


@router.post("/alerts/{aid}/read")
def read_alert(aid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    rows = db.scalars(select(Alert).where(Alert.org_id == actor.org_id)).all() if aid == "all" else [db.get(Alert, aid)]
    for a in rows:
        if not a or a.org_id != actor.org_id:
            raise HTTPException(404, "Alert not found")
        if actor.user.id not in (a.read_by or []):
            a.read_by = [*(a.read_by or []), actor.user.id]
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- community reports by WhatsApp / SMS

REF_RE = re.compile(r"\bFP[\s\-_]?(\d{4})[\s\-_]?(\d{4})\b", re.I)
KEYWORDS = [  # English, Nigerian Pidgin and a little Hausa; first match wins
    ("facility_not_in_use", ("not open", "never open", "locked", "no staff", "no nurse", "not in use", "no doctor", "dem never open")),
    ("no_work", ("no work", "nobody", "no one", "abandon", "never come", "no builders", "stopped", "don stop", "no dey work",
                 "babu aiki", "no roof", "only wall")),
    ("poor_quality", ("crack", "poor", "leak", "collapse", "substandard", "bad work", "spoil")),
    ("facility_in_use", ("in use", "open now", "patients", "working well", "dey use am")),
    ("progress_seen", ("working", "progress", "dey work", "started", "lorry", "ana aiki", "building")),
]
REPLY = {
    "ok": "Thank you. Report {rid} for {ref} was received. Independent monitors will review it; the contractor cannot delete it. "
          "Thank you o, we don receive am.",
    "noref": "Thank you. Please start your message with the project code on the site sign, for example: FP-2026-0002 no builders for 3 weeks.",
    "short": "Please describe what you saw (at least a few words), after the project code.",
    "unknown": "We could not find a public project with the code {ref}. Please check the code on the site sign.",
    "limit": "Thank you. You have sent several reports already; please try again later.",
}


def guess_category(text: str) -> str:
    t = text.lower()
    for cat, words in KEYWORDS:
        if any(w in t for w in words):
            return cat
    return "other"


def _store_photo(data: bytes, mime: str) -> tuple[str, str, str]:
    sha = hashlib.sha256(data).hexdigest()
    ext = {"image/png": ".png", "image/webp": ".webp"}.get(mime, ".jpg")
    path = STORAGE_DIR / "community" / f"{sha}{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return sha, str(path.relative_to(STORAGE_DIR)), mime


def receive_message(db: Session, channel: str, sender: str, body: str, media: list[tuple[str, str]] = ()) -> tuple[str, CommunityReport | None]:
    """Turn 'FP-2026-0002 <what I saw>' from a phone into a community report. Returns (reply text, report)."""
    m = REF_RE.search(body or "")
    if not m:
        return REPLY["noref"], None
    ref = f"FP-{m.group(1)}-{m.group(2)}"
    message = (body[:m.start()] + body[m.end():]).strip(" :-,.\n\t")
    if len(message) < 5:
        return REPLY["short"], None
    try:
        p = _public_project(db, ref)
    except HTTPException:
        return REPLY["unknown"].format(ref=ref), None
    src = hmac.new(SECRET, f"{channel}:{sender}".encode(), hashlib.sha256).hexdigest()  # the phone number is never stored
    try:
        _limit(f"{src}:{p.id}", 5, 3600)
        _limit(src, 20, 86400)
    except HTTPException:
        return REPLY["limit"], None
    r = CommunityReport(project_id=p.id, category=guess_category(message), message=message[:2000], source_hash=src, channel=channel)
    for url, mime in media[:1]:
        data = _fetch_media(url)
        if data and len(data) <= 8 * 1024 * 1024 and is_image(mime):
            r.photo_sha256, r.photo_path, r.photo_mime = _store_photo(data, mime)
    db.add(r)
    db.flush()
    audit(db, None, "community_report.received", "community_report", r.id, p.id,
          {"category": r.category, "channel": channel, "has_photo": bool(r.photo_sha256), "photo_sha256": r.photo_sha256 or None,
           "has_location": False, "identified": False})
    db.commit()
    return REPLY["ok"].format(rid=r.id, ref=ref), r


def _fetch_media(url: str) -> bytes | None:
    sid, tok = os.environ.get("TWILIO_ACCOUNT_SID"), os.environ.get("TWILIO_AUTH_TOKEN")
    if not (sid and tok and url.startswith("https://api.twilio.com/")):
        return None  # only fetch from Twilio, with its credentials
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Basic " + base64.b64encode(f"{sid}:{tok}".encode()).decode()})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read(8 * 1024 * 1024 + 1)
    except Exception as e:
        log.warning("media fetch failed: %s", e)
        return None


def _twilio_valid(request: Request, params: dict) -> bool:
    tok = os.environ.get("TWILIO_AUTH_TOKEN", "")
    base = (os.environ.get("FIELDPROOF_API_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or str(request.base_url)).rstrip("/")
    url = base + request.url.path + (f"?{request.url.query}" if request.url.query else "")
    payload = url + "".join(k + params[k] for k in sorted(params))
    want = base64.b64encode(hmac.new(tok.encode(), payload.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(want, request.headers.get("x-twilio-signature", ""))


@router.post("/inbound/{channel}")
async def inbound(channel: str, request: Request, db: Session = Depends(get_db)):
    """Webhook for an SMS or WhatsApp provider (Twilio format, or JSON {from, body}). Authenticated by Twilio's request
    signature when TWILIO_AUTH_TOKEN is set, otherwise by ?token=FIELDPROOF_INBOUND_TOKEN."""
    if channel not in ("whatsapp", "sms"):
        raise HTTPException(404, "Unknown channel")
    is_json = "json" in (request.headers.get("content-type") or "")
    params = (await request.json()) if is_json else {k: str(v) for k, v in (await request.form()).items()}
    if os.environ.get("TWILIO_AUTH_TOKEN"):
        if is_json or not _twilio_valid(request, params):
            raise HTTPException(403, "Invalid signature")
    elif os.environ.get("FIELDPROOF_INBOUND_TOKEN"):
        if not hmac.compare_digest(request.query_params.get("token", ""), os.environ["FIELDPROOF_INBOUND_TOKEN"]):
            raise HTTPException(403, "Invalid token")
    else:
        raise HTTPException(503, "Messaging is not configured on this server")
    sender = str(params.get("From") or params.get("from") or "")
    body = str(params.get("Body") or params.get("body") or "")
    media = [(params.get(f"MediaUrl{i}", ""), params.get(f"MediaContentType{i}", "")) for i in range(int(params.get("NumMedia", 0) or 0))]
    reply, r = receive_message(db, channel, sender, body, media)
    if is_json:
        return {"reply": reply, "report_id": r.id if r else None}
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(reply)}</Message></Response>',
                    media_type="application/xml")


class SimIn(BaseModel):
    channel: str = "whatsapp"
    body: str


@router.post("/projects/{pid}/simulate-message")
def simulate_message(pid: str, body: SimIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Demo servers only: send a message as if from a resident's phone, through the same path as the real webhook."""
    if os.environ.get("FIELDPROOF_DEMO_RESET", "").lower() not in ("on", "1", "true") or not actor.user.email.endswith(".demo"):
        raise HTTPException(403, "Message simulation is only available on the demo server")
    p = get_project_for(db, pid, actor)
    if body.channel not in ("whatsapp", "sms"):
        raise HTTPException(400, "channel must be whatsapp or sms")
    text = body.body if REF_RE.search(body.body) else f"{p.ref} {body.body}"
    reply, r = receive_message(db, body.channel, f"demo:{actor.user.id}", text)
    return {"reply": reply, "report_id": r.id if r else None}


# ---------------------------------------------------------------- payment decision memo

@router.get("/projects/{pid}/payment-memo.pdf")
def payment_memo(pid: str, request: Request, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """One page for the person approving the next payment: the verdict, what to release or hold per milestone and why,
    the evidence it rests on, and signature blocks. Registered so its QR code can confirm it is genuine."""
    from .serial import project_dict
    p = get_project_for(db, pid, actor)
    st = project_state(db, p)
    serious = db.scalars(select(Discrepancy).where(
        Discrepancy.project_id == p.id, Discrepancy.status.in_(("open", "under_investigation", "further_inspection")),
        Discrepancy.severity.in_(("critical", "high")))).all()
    chain = verify_chain(db)
    by = f"{actor.user.name} ({actor.org_name})"
    issue = ReportIssue(project_id=p.id, issued_by=by, audit_head=chain.get("head", ""), audit_events=chain.get("checked", 0))
    db.add(issue)
    db.flush()
    origin = (os.environ.get("FIELDPROOF_PUBLIC_URL") or request.headers.get("origin") or "http://localhost:3000").rstrip("/")
    last_insp = max((m["observed_at"] for m in st["milestones"] if m["observed_at"]), default=None)
    pdf = build_memo({
        "project": project_dict(db, p), "state": st, "generated_by": by, "last_inspection": last_insp,
        "serious": [{"id": d.id, "severity": d.severity, "title": d.title} for d in serious],
        "verification": {"id": issue.id, "url": f"{origin}/verify?r={issue.id}"},
    })
    issue.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
    v = st["verdict"]
    issue.summary = {"document": "payment_memo", "ref": p.ref, "name": p.name, "is_simulated": p.is_simulated,
                     "verdict": v["label"], "recommended_release": v["recommended_release"], "currency": p.currency,
                     **{k: st["progress"][k] for k in ("reported_pct", "observed_pct", "verified_pct")},
                     "disbursed": st["finance"]["disbursed"], "paid_ahead_of_verified": v["paid_ahead_of_verified"]}
    audit(db, actor, "payment_memo.generated", "project", p.id, p.id,
          {"report_id": issue.id, "pdf_sha256": issue.pdf_sha256, "verdict": v["label"], "recommended_release": v["recommended_release"]})
    db.commit()
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{p.ref}-payment-memo.pdf"', "X-Report-Id": issue.id})
