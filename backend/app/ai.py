"""AI-assisted evidence intelligence (FR-07).

Providers (FIELDPROOF_AI_PROVIDER = groq | claude | auto; auto prefers Groq when GROQ_API_KEY is set):
- Groq (OpenAI-compatible API): text model GROQ_MODEL (default openai/gpt-oss-120b),
  vision model GROQ_VISION_MODEL (default qwen/qwen3.8-27b).
- Claude: FIELDPROOF_MODEL (default claude-opus-5-5) via the Anthropic SDK.

Every capability here produces *suggestions* that are stored and labelled as
AI-generated. AI never issues verification decisions or sets severity.
With no provider configured, the investigation assistant falls back to a
deterministic, rule-derived answer; the response says which engine produced it.
"""
import base64
import json
import logging
import os

import httpx

from .storage import file_path

log = logging.getLogger("fieldproof.ai")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_VISION_MODEL = os.environ.get("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
CLAUDE_MODEL = os.environ.get("FIELDPROOF_MODEL", "claude-opus-5-5")

_claude = None


def _claude_client():
    global _claude
    if _claude is None:
        try:
            import anthropic
            c = anthropic.Anthropic()
            # Credentials resolve from ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
            _claude = c if (c.api_key or c.auth_token or c.credentials) else False
        except Exception as e:
            log.warning("Claude client unavailable: %s", e)
            _claude = False
    return _claude or None


def provider() -> str | None:
    if os.environ.get("FIELDPROOF_AI", "").lower() == "off":
        return None
    choice = os.environ.get("FIELDPROOF_AI_PROVIDER", "auto").lower()
    if choice in ("groq", "auto") and os.environ.get("GROQ_API_KEY"):
        return "groq"
    if choice in ("claude", "auto") and _claude_client():
        return "claude"
    return None


def ai_enabled() -> bool:
    return provider() is not None


def model_label(vision: bool = False) -> str:
    p = provider()
    if p == "groq":
        return f"groq:{GROQ_VISION_MODEL if vision else GROQ_MODEL}"
    if p == "claude":
        return f"claude:{CLAUDE_MODEL}"
    return "rules"


MODEL = model_label()  # label shown in health/assistant responses


def _structured(system: str, text: str, schema: dict, images: list[tuple[str, bytes]] = (),
                effort: str = "medium", max_tokens: int = 16000) -> dict:
    p = provider()
    if p == "groq":
        return _groq(system, text, schema, images)
    if p == "claude":
        return _claude_call(system, text, schema, images, effort, max_tokens)
    raise RuntimeError("No AI provider configured")


def _groq(system: str, text: str, schema: dict, images) -> dict:
    content: list | str = text
    if images:
        content = [{"type": "image_url", "image_url": {"url": f"data:{m};base64,{base64.standard_b64encode(b).decode()}"}}
                   for m, b in images] + [{"type": "text", "text": text}]
    body = {
        "model": GROQ_VISION_MODEL if images else GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "fieldproof_output", "schema": schema, "strict": True}},
        "temperature": 0.2,
        "max_completion_tokens": int(os.environ.get("GROQ_MAX_TOKENS", "2500")),
    }
    r = httpx.post(GROQ_URL, json=body, timeout=120,
                   headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
    if r.status_code >= 400:
        raise RuntimeError(f"Groq API {r.status_code}: {r.text[:300]}")
    choice = r.json()["choices"][0]
    if choice.get("finish_reason") == "length":
        raise RuntimeError("The model response was truncated")
    return json.loads(choice["message"]["content"])


def _claude_call(system: str, text: str, schema: dict, images, effort: str, max_tokens: int) -> dict:
    content: list | str = text
    if images:
        content = [{"type": "image", "source": {"type": "base64", "media_type": m,
                                                "data": base64.standard_b64encode(b).decode()}} for m, b in images]
        content.append({"type": "text", "text": text})
    resp = _claude_client().beta.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("The model declined this request")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("The model response was truncated")
    return json.loads(next(b.text for b in resp.content if b.type == "text"))


# ---------------------------------------------------------------- F. investigation assistant

STATEMENT_TYPES = ["verified_fact", "reported_claim", "missing_information", "analytical_recommendation"]

ASSISTANT_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "statements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": STATEMENT_TYPES},
                    "text": {"type": "string"},
                    "record_refs": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["type", "text", "record_refs"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "statements"],
    "additionalProperties": False,
}

ASSISTANT_SYSTEM = """You are the investigation assistant inside FieldProof, a project delivery assurance platform used by development funders and independent monitors.

You answer an authorised reviewer's question about one project, using only the project records supplied in <records>. Each record has an ID (PRJ-, MS-, EV-, FIN-, DOC-, VD-, DSC-, HO-, UC-).

How to answer:
- Classify every statement as exactly one of:
  - verified_fact: supported by a human verification decision (VD-) or by an authoritative record such as an approved budget or contract value.
  - reported_claim: something a contractor, implementer or submitter asserted that has not been independently verified. Field inspections awaiting review are reported claims by the monitor, though they are independent of the contractor; say so.
  - missing_information: evidence or records that are required or would be needed but are absent.
  - analytical_recommendation: your own analysis or a suggested next step.
- Cite the IDs of the records each statement relies on in record_refs. Use only IDs that appear in the records. A statement with no supporting record must be missing_information or analytical_recommendation.
- Be precise with numbers and currency. Distinguish reported, independently observed and human-verified completion.
- Never state or imply that a person or organisation committed fraud or corruption. Discrepancies are inconsistencies to investigate; similarity, GPS distance or missing documents are signals, not proof.
- Do not treat disbursement percentage as if it should equal physical completion; refer to the milestone payment schedule.
- Keep the summary to two or three sentences that answer the question directly, then give the statements, most important first. Aim for 4 to 10 statements."""


def ask_assistant(records: dict, question: str) -> dict:
    content = (f"<records>\n{json.dumps(records, separators=(',', ':'), default=str)}\n</records>\n\n"
               f"<question>{question}</question>")
    return _structured(ASSISTANT_SYSTEM, content, ASSISTANT_SCHEMA, effort="medium")


# ---------------------------------------------------------------- B. evidence comparison (vision)

EVIDENCE_SCHEMA = {
    "type": "object",
    "properties": {
        "observed_elements": {"type": "array", "items": {"type": "string"}},
        "assessment": {"type": "string", "enum": ["supports", "partially_supports", "does_not_support", "unclear"]},
        "estimated_stage": {"type": "string"},
        "image_quality": {"type": "string", "enum": ["clear", "acceptable", "poor"]},
        "summary": {"type": "string"},
        "suggested_reviewer_checks": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["observed_elements", "assessment", "estimated_stage", "image_quality", "summary", "suggested_reviewer_checks"],
    "additionalProperties": False,
}

EVIDENCE_SYSTEM = """You assist human verifiers on a construction and development project assurance platform. You look at field evidence photographs and compare what is visible with the milestone they were submitted against.

Describe only what is visible. Do not guess at things outside the frame, and do not judge anyone's honesty. If an image is a diagram, a placeholder or does not show the site, say that it is unclear. Your output is a suggestion that a human reviewer will check against the original media."""


def assess_evidence(milestone: dict, claim: dict, images: list[tuple[str, bytes]]) -> dict:
    imgs = [(m, d) for m, d in images[:4] if m in ("image/jpeg", "image/png", "image/gif", "image/webp")]
    if not imgs:
        raise ValueError("no supported images")
    text = (f"Milestone: {json.dumps(milestone)}\nSubmission claim: {json.dumps(claim)}\n\n"
            "Does the visible evidence support the claimed milestone progress?")
    return _structured(EVIDENCE_SYSTEM, text, EVIDENCE_SCHEMA, images=imgs, effort="low", max_tokens=4000)


# ---------------------------------------------------------------- A. document intelligence

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string"},
        "fields": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "value": {"type": "string"},
                    "page": {"type": "integer"},
                    "quote": {"type": "string"},
                },
                "required": ["name", "value", "page", "quote"],
                "additionalProperties": False,
            },
        },
        "suggested_financial_records": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "record_type": {"type": "string", "enum": ["budget_approval", "contract_award", "payment", "disbursement",
                                                               "variation_order", "invoice", "completion_certificate"]},
                    "amount": {"type": "number"},
                    "record_date": {"type": "string"},
                    "reference": {"type": "string"},
                    "description": {"type": "string"},
                    "page": {"type": "integer"},
                    "quote": {"type": "string"},
                },
                "required": ["record_type", "amount", "record_date", "reference", "description", "page", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["document_type", "fields", "suggested_financial_records"],
    "additionalProperties": False,
}

EXTRACT_SYSTEM = """You extract structured information from project documents (contracts, invoices, payment records, inspection reports, completion certificates) for a project assurance platform.

For every value, give the 1-based page number and an exact short quote from the document that contains it, so a reviewer can trace it to the original. Extract only what the document states; leave out anything you would have to infer. Use ISO dates (YYYY-MM-DD) and plain numbers for amounts (no currency symbols or separators). If a date is unknown, use an empty string."""


def pdf_pages_text(doc) -> list[str]:
    import pymupdf
    with pymupdf.open(file_path(doc)) as pdf:
        return [page.get_text() for page in pdf]


def extract_document(doc) -> dict:
    if doc.mime == "application/pdf":
        pages = pdf_pages_text(doc)
        text = "\n".join(f"<page number=\"{i + 1}\">\n{t}\n</page>" for i, t in enumerate(pages))
        content = f"<document filename=\"{doc.filename}\">\n{text}\n</document>"
    elif doc.mime.startswith("text/") or doc.filename.lower().endswith((".txt", ".csv", ".md")):
        content = f"<document filename=\"{doc.filename}\">\n<page number=\"1\">\n{file_path(doc).read_text(errors='replace')}\n</page>\n</document>"
    elif doc.mime in ("image/jpeg", "image/png", "image/webp"):
        return _structured(EXTRACT_SYSTEM, f"Document image: {doc.filename} (treat as page 1).", EXTRACT_SCHEMA,
                           images=[(doc.mime, file_path(doc).read_bytes())], effort="low")
    else:
        raise ValueError("Unsupported document type for extraction")
    return _structured(EXTRACT_SYSTEM, content, EXTRACT_SCHEMA, effort="low")


# ---------------------------------------------------------------- voice field notes

WHISPER_MODEL = os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3")
LANGS = {"ha": "Hausa", "yo": "Yoruba", "ig": "Igbo", "en": "English", "pcm": "Nigerian Pidgin"}


def voice_enabled() -> bool:
    return os.environ.get("FIELDPROOF_AI", "on").lower() != "off" and bool(os.environ.get("GROQ_API_KEY"))


def transcribe(audio: bytes, filename: str, mime: str, language: str | None = None) -> dict:
    """Speech to text with Whisper on Groq. Pidgin has no Whisper code, so it is transcribed as English."""
    data = {"model": WHISPER_MODEL, "response_format": "verbose_json", "temperature": "0"}
    if language in ("ha", "yo", "en"):
        data["language"] = language
    r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", data=data, timeout=120,
                   files={"file": (filename or "voice-note.webm", audio, mime or "audio/webm")},
                   headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
    if r.status_code >= 400:
        raise RuntimeError(f"Transcription failed ({r.status_code}): {r.text[:200]}")
    j = r.json()
    return {"text": (j.get("text") or "").strip(), "language": j.get("language"), "duration_s": j.get("duration")}


VOICE_SYSTEM = """You turn a field officer's spoken site-inspection note into a structured draft for a project-assurance record.
The note may be in Hausa, Yoruba, Igbo, Nigerian Pidgin or English, or a mix of them, and the transcript may contain recognition errors.

Rules:
- Use only what the speaker said. Do not invent quantities, percentages or findings. If the speaker gave no completion estimate, observed_pct is null.
- english_note: a faithful, plain English rendering of the note, written in the first person as an inspection record.
- milestone_id: the ID of the milestone the note is about, chosen from the list provided, or "" if unclear.
- satisfies: only required-evidence items for that milestone that the speaker says they captured or checked, copied exactly from the list.
- issues: concrete problems the speaker reported (e.g. "no workers on site", "roof sheets missing").
- uncertain: words or passages you could not confidently understand or translate.
This is a draft. A person reviews and confirms it before it is submitted."""

VOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "detected_language": {"type": "string"},
        "english_note": {"type": "string"},
        "milestone_id": {"type": "string"},
        "observed_pct": {"type": ["number", "null"]},
        "satisfies": {"type": "array", "items": {"type": "string"}},
        "issues": {"type": "array", "items": {"type": "string"}},
        "uncertain": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["detected_language", "english_note", "milestone_id", "observed_pct", "satisfies", "issues", "uncertain"],
    "additionalProperties": False,
}


def structure_voice_note(transcript: str, language_hint: str | None, milestones: list[dict], project_name: str) -> dict:
    ms = "\n".join(f"- {m['id']}: {m['seq']}. {m['name']} (required evidence: {', '.join(m['required_evidence']) or 'none'})"
                   for m in milestones)
    hint = LANGS.get(language_hint or "", "not specified")
    text = (f"<project>{project_name}</project>\n<milestones>\n{ms}\n</milestones>\n"
            f"<language_hint>{hint}</language_hint>\n<transcript>\n{transcript}\n</transcript>")
    out = _structured(VOICE_SYSTEM, text, VOICE_SCHEMA, effort="low", max_tokens=4000)
    ids = {m["id"] for m in milestones}
    if out.get("milestone_id") not in ids:
        out["milestone_id"] = ""
    req = next((m["required_evidence"] for m in milestones if m["id"] == out["milestone_id"]), [])
    out["satisfies"] = [s for s in out.get("satisfies", []) if s in req]
    if out.get("observed_pct") is not None:
        out["observed_pct"] = max(0.0, min(100.0, float(out["observed_pct"])))
    return out
