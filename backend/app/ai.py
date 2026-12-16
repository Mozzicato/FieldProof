"""AI-assisted evidence intelligence (FR-07), powered by Claude.

Every capability here produces *suggestions* that are stored and labelled as
AI-generated. AI never issues verification decisions or sets severity.

If no Claude credentials are configured, the investigation assistant falls
back to a deterministic, rule-derived answer so the product still works
offline; the response says which engine produced it.
"""
import base64
import json
import logging
import os

from .storage import file_path

log = logging.getLogger("fieldproof.ai")

MODEL = os.environ.get("FIELDPROOF_MODEL", "claude-opus-5-5")

_client = None


def client():
    global _client
    if _client is None:
        try:
            import anthropic
            c = anthropic.Anthropic()
            # Credentials resolve from ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
            _client = c if (c.api_key or c.auth_token or c.credentials) else False
            if not _client:
                log.warning("No Claude credentials found; AI features use rule-based fallbacks")
        except Exception as e:  # no credentials / SDK problem
            log.warning("Claude client unavailable: %s", e)
            _client = False
    return _client or None


def ai_enabled() -> bool:
    if os.environ.get("FIELDPROOF_AI", "").lower() == "off":
        return False
    return client() is not None


def _structured(system: str, content: list | str, schema: dict, effort: str = "medium", max_tokens: int = 16000) -> dict:
    c = client()
    resp = c.beta.messages.create(
        model=MODEL,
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
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)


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
    content = (f"<records>\n{json.dumps(records, indent=1, default=str)}\n</records>\n\n"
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
    content: list = []
    for mime, data in images[:4]:
        if mime not in ("image/jpeg", "image/png", "image/gif", "image/webp"):
            continue
        content.append({"type": "image", "source": {"type": "base64", "media_type": mime,
                                                     "data": base64.standard_b64encode(data).decode()}})
    if not content:
        raise ValueError("no supported images")
    content.append({"type": "text", "text": (
        f"Milestone: {json.dumps(milestone)}\nSubmission claim: {json.dumps(claim)}\n\n"
        "Does the visible evidence support the claimed milestone progress?")})
    return _structured(EVIDENCE_SYSTEM, content, EVIDENCE_SCHEMA, effort="low", max_tokens=4000)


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
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": doc.mime,
                                         "data": base64.standard_b64encode(file_path(doc).read_bytes()).decode()}},
            {"type": "text", "text": f"Document image: {doc.filename} (treat as page 1)."},
        ]
    else:
        raise ValueError("Unsupported document type for extraction")
    return _structured(EXTRACT_SYSTEM, content, EXTRACT_SCHEMA, effort="low")
