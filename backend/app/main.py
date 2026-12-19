"""FieldProof API — Prove what was promised. Verify what was delivered."""
import logging
import os
import threading
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from . import ai
from .db import Base, SessionLocal, add_missing_columns, engine
from .routes_core import router as core
from .routes_evidence import router as evidence
from .routes_intel import router as intel
from .routes_ops import router as ops
from .routes_ops import schedule_scan
from .routes_public import router as public, autoreset_loop, demo_enabled, note_activity

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("fieldproof")
Base.metadata.create_all(engine)
add_missing_columns()


def _keepalive(url: str, every: int, stop: threading.Event):
    """Ping our own public URL so the free Render instance never idles out (inbound traffic resets its idle timer)."""
    while not stop.wait(every):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                log.info("keep-alive ping %s -> %s", url, r.status)
        except Exception as e:
            log.warning("keep-alive ping failed: %s", e)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = threading.Event()
    base = os.environ.get("FIELDPROOF_KEEPALIVE_URL") or os.environ.get("RENDER_EXTERNAL_URL")  # Render sets the latter
    if base and os.environ.get("FIELDPROOF_KEEPALIVE", "on").lower() != "off":
        every = int(os.environ.get("FIELDPROOF_KEEPALIVE_SECONDS", "600"))
        threading.Thread(target=_keepalive, args=(base.rstrip("/") + "/api/health", every, stop), daemon=True).start()
        log.info("keep-alive enabled: pinging %s every %ss", base, every)
    if demo_enabled() and os.environ.get("FIELDPROOF_DEMO_AUTORESET", "on").lower() != "off":
        threading.Thread(target=autoreset_loop, daemon=True).start()
        log.info("demo auto-reset enabled after idle time with changes")
    yield
    stop.set()


app = FastAPI(title="FieldProof API", version="1.0.0-mvp", lifespan=lifespan,
              description="Project delivery assurance and evidence intelligence.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("FIELDPROOF_CORS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()],
    # e.g. https://fieldproof.*\.vercel\.app to accept Vercel production and preview URLs
    allow_origin_regex=os.environ.get("FIELDPROOF_CORS_REGEX") or None,
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)
app.include_router(core)
app.include_router(evidence)
app.include_router(intel)
app.include_router(public)
app.include_router(ops)


@app.middleware("http")
async def watch_verdicts(request, call_next):
    """After any successful change, re-check project verdicts in the background and raise alerts on a change."""
    resp = await call_next(request)
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health":  # keep-alive pings are not visitors
        changed = request.method in ("POST", "PUT", "PATCH", "DELETE") and resp.status_code < 400 \
            and not path.startswith(("/api/demo/reset", "/api/auth/", "/api/alerts", "/api/public/reports/check"))
        note_activity(changed)
        if changed:
            schedule_scan()
    return resp


@app.get("/api/health")
def health():
    """Liveness + database check. Also the target of the keep-alive pings."""
    with SessionLocal() as s:
        s.execute(text("SELECT 1"))
    return {"ok": True, "database": "ok", "ai_enabled": ai.ai_enabled(), "model": ai.model_label()}
