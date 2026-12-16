"""FieldProof API — Prove what was promised. Verify what was delivered."""
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import ai
from .db import Base, engine
from .routes_core import router as core
from .routes_evidence import router as evidence
from .routes_intel import router as intel

logging.basicConfig(level=logging.INFO)
Base.metadata.create_all(engine)

app = FastAPI(title="FieldProof API", version="1.0.0-mvp",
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


@app.get("/api/health")
def health():
    return {"ok": True, "ai_enabled": ai.ai_enabled(), "model": ai.MODEL}
