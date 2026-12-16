# FieldProof — Hackathon MVP

**Prove what was promised. Verify what was delivered.**

FieldProof is a project-delivery assurance platform for development funders, monitors and assurance teams. It connects four things for each project: the approved scope and budget, the contract and payments, field evidence, and post-completion use. It then flags where they disagree. Product requirements are in [prd.md](prd.md).

> The demo project is **fictional and labelled as simulated data** throughout the UI and the PDF report (PRD §12).

## Run it

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
# 1. Backend (FastAPI, port 8000)
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv -r requirements.txt
.venv/Scripts/python seed.py          # macOS/Linux: .venv/bin/python seed.py — wipes local data and seeds the PRD §12 scenario
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# 2. Frontend (Next.js, port 3000)
cd frontend
npm install
npm run dev                           # or: npm run build && npm start
```

Open http://localhost:3000. The sign-in page has one-click demo accounts (password `fieldproof-demo`):

| Account | Role |
|---|---|
| amaka@northbridge.demo | Portfolio Manager (funder) |
| ibrahim@sahelbuild.demo | Project Manager (contractor) |
| grace@sentinel.demo | Field Officer (independent monitor) |
| daniel@clearview.demo | Independent Verifier (assurance firm) |
| admin@northbridge.demo | Organisation Admin (funder) |

### AI (optional): Groq or Claude

The investigation assistant, photo-vs-milestone comparison and document extraction use **Groq** by default (`openai/gpt-oss-120b` for text and `qwen/qwen3.8-27b` for photos; change them with `GROQ_MODEL` and `GROQ_VISION_MODEL`). Put the key in `backend/.env`:

```bash
GROQ_API_KEY=gsk_...
```

Claude also works: set `FIELDPROOF_AI_PROVIDER=claude` and provide Anthropic credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`). The model defaults to `claude-opus-5-5`; set `FIELDPROOF_MODEL` to change it. On Groq's free tier the assistant sends a compact view of the records so a request stays under the tokens-per-minute limit.

If no credentials are found, the app runs in **rules mode**. The assistant then builds its answer from the rule engine and the project records, and it still cites every record. Set `FIELDPROOF_AI=off` to force rules mode.

### Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q
```

The tests run against the seeded scenario and cover the PRD §19 acceptance criteria:

- Reported, observed and verified progress are kept separate.
- Every seeded discrepancy is detected.
- Every piece of evidence is attributed and linked to a milestone.
- A contractor can't verify its own work or submit an inspection.
- Repeated offline submissions are not duplicated.
- Resolving a discrepancy needs notes, and the audit chain stays intact.
- Assistant statements cite their records.
- The PDF and CSV exports work.
- Organisations can only see their own projects.

## Beyond the PRD: what makes it stand out

- **Payment release gate.** For each milestone, FieldProof recommends release, partial release or hold. Only human-verified work supports a release; field observation alone is "pending verification" and contractor claims alone support nothing. Open high or critical discrepancies and missing required evidence block a release. A manual payment above the evidence-backed amount is refused (`409 payment_gate`) unless an override reason is given, and that override goes into the audit trail. The dashboard shows ₦ paid ahead of verified work across the whole portfolio.
- **Trend and forecast.** Reported, observed, verified and paid lines over time, plus the planned curve from milestone due dates. Completion is forecast from the independently observed rate only, never from claims. In the demo: 73.7% of the contract was paid before the first independent inspection, and the forecast is 447 days late.
- **Voice field notes in Hausa, Yoruba, Igbo, Pidgin or English.** Whisper (`whisper-large-v3` on Groq) transcribes the note and the LLM turns it into a structured inspection draft: milestone, observed %, evidence items, issues. Nothing is saved until the field officer confirms it. The recording is attached as evidence and its SHA-256 is audited. A Pidgin sample is included (`frontend/public/samples`).
- **Reports anyone can check.** Every PDF carries a QR code and a report ID. Its SHA-256 and the audit-chain head at the time of issue are registered. On the public `/verify` page, anyone can drop the PDF in: the browser hashes it locally and FieldProof confirms whether it is genuine and unaltered, still anchored in an intact audit chain, and whether newer reports exist.
- **Story-led landing page and a guided judge tour.** Live headline figures come from the simulated project, with one-click entry as any role. A floating 9-step tour switches roles automatically and highlights each key moment.
- **Satellite view.** Every site map can switch between street and satellite imagery.

## The 3-minute demo (PRD §12)

Open the site and click **Take the 3-minute guided tour**. It walks through the steps below and switches roles for you.

1. **Portfolio**: the healthcare centre shows 80% reported against 35% observed and 20% verified, with 74% of the contract already paid.
2. **Project → Overview**: the assurance position states why the 80% claim isn't independently supported. The milestone ledger shows each claim next to the evidence and the payment.
3. **Discrepancies**: 13 rule-detected findings, including:
   - a critical gap between reported and observed progress
   - a roofing photo reused from another project (perceptual hash)
   - contractor GPS 3.9 km from the site
   - a payment that isn't linked to any milestone
   - payments made ahead of the evidence
   - required evidence that is missing

   Open one, assign Zainab or Daniel (Clearview) as independent reviewer, and add notes.
4. **Investigate**: ask *"Explain which records contradict one another."* Each statement is labelled as a verified fact, a reported claim, missing information or a recommendation, and its record IDs open the source record.
5. As **Daniel**, open the **Verification queue**, review the structural inspection and record a decision. The verified % updates.
6. Click **Assurance report (PDF)**. It covers the 12 sections required by FR-10, with evidence references, SHA-256 file hashes and the audit trail with a chain-integrity check.

## What's built (against the PRD)

| PRD | Implementation |
|---|---|
| FR-01 orgs & roles | Organisation registration, member invitations, 6 roles. Access is limited to orgs attached to a project. Separation of duties: delivery orgs can't verify their own work or file "independent" inspections. Admin activity log. |
| FR-02 project identity | `PRJ-` ID plus a human reference `FP-YYYY-NNNN`. A project with the same name, location and contract reference is rejected. Funder, implementer, contractor, monitor and assurance parties are recorded. |
| FR-03 milestones | Scope weight, scheduled payment, completion criteria, required evidence. Reported % changes only through an attributable progress report. |
| FR-04 finance | Manual entry, CSV/Excel import (the file is kept as the source document), AI extraction from documents with page and quote, confirmed by a person. Reconciliation follows the payment schedule (disbursement % is never treated as physical %). |
| FR-05 evidence | Photos and files, GPS (device or EXIF), timestamps, milestone link, required-evidence tagging. Provenance is kept in separate layers: user-entered, server-recorded, extracted metadata, AI-generated, human decision. Originals are content-addressed and never overwritten. |
| FR-06 verification | Queue, the six FR-06 checks, all six statuses, notes required for negative decisions. Only people can issue decisions. |
| FR-07 AI | Investigation assistant with typed, cited statements (uncited "facts" are downgraded). Background photo-vs-milestone comparison, labelled as unverified. Document extraction. Duplicate-image and location checks. |
| FR-08 discrepancies | 8 rules (R1–R8) plus AI signals. All 8 categories and 4 severities. Severity comes from documented rules with a stated basis, and reviewers can adjust it. Findings refresh themselves until a person takes them on. |
| FR-09 handover & use | Handover with certificate and verification, utilisation checks, beneficiary feedback (consent required). Handover without a certificate and handover with no follow-up check are both flagged. |
| FR-10 reports | PDF with the 12 sections and the audit appendix. CSV exports of milestones, finance, evidence, discrepancies and decisions. |
| NFR-01/02 | Hash-chained, append-only audit trail with integrity check. Idempotent submissions (`client_submission_id`). Original timestamps kept. |
| NFR-03 offline | Field capture saves to an IndexedDB outbox and syncs when back online; the server de-duplicates. |
| §10 risk logic | Completeness, consistency and verification confidence are reported separately. No fraud score. All thresholds can be changed under Organisation → Discrepancy rules. |

### MVP simplifications

These are deliberate shortcuts for the hackathon:

- **Database**: SQLite by default. Set `DATABASE_URL` for PostgreSQL. PostGIS isn't needed yet, because distance is computed with haversine.
- **Auth**: built-in PBKDF2 passwords and HMAC tokens instead of Supabase Auth. Invited users get a temporary password rather than an email invite.
- **Background work**: FastAPI background tasks instead of Celery.
- **AI photo checks**: these need a Groq or Claude key. Duplicate detection does not need them.

## Deployment

- **API on Render** uses [render.yaml](render.yaml), a Blueprint on the free plan. The start command loads the demo scenario only when the database is empty.
- **Keep-alive:** free Render services sleep after about 15 idle minutes. Two things stop that:
  1. The API pings its own `/api/health` every 10 minutes. That endpoint also queries the database. The address comes from `RENDER_EXTERNAL_URL`. Turn it off with `FIELDPROOF_KEEPALIVE=off`, or change the interval with `FIELDPROOF_KEEPALIVE_SECONDS`.
  2. [.github/workflows/keepalive.yml](.github/workflows/keepalive.yml) pings the same address from GitHub Actions every 10 minutes. This wakes the API if Render restarted it. Set the repository variable `FIELDPROOF_API_URL` if the Render URL is different.

  One service running all month fits inside the free plan's 750 instance-hours. The free filesystem is still ephemeral, so data resets on every deploy or restart.
- **Frontend on Vercel:** set the root directory to `frontend` and set `NEXT_PUBLIC_API_URL` to the Render URL.

## Layout

```
backend/   FastAPI app (app/), seed.py, tests/
frontend/  Next.js 16 app router UI (src/app, src/components, src/lib)
prd.md     Product requirements
```
