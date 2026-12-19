# FieldProof

[![Tests](https://github.com/Mozzicato/FieldProof/actions/workflows/tests.yml/badge.svg)](https://github.com/Mozzicato/FieldProof/actions/workflows/tests.yml)

**Prove what was promised. Verify what was delivered.**

> ### For judges: see it in 60 seconds
> 1. Open **https://fieldproof-zeta.vercel.app** and click **Take the 3-minute guided tour**, or **Explore as any role** (no sign-up).
>    On the sign-in page, one click on a demo account signs you in (password `fieldproof-demo`).
> 2. **Portfolio:** each project has one call. The healthcare centre says **Hold further payment**: ₦70m paid, 35% built.
> 3. Open it: the verdict, the next steps, the release gate and the **Payment memo to sign (PDF)**.
> 4. **Community** tab: a resident's WhatsApp report in Pidgin. Then open the
>    [public site page](https://fieldproof-zeta.vercel.app/p/FP-2026-0002) on your phone and switch to Hausa, Yorùbá, Igbo or Pidgin.
> 5. **Alerts** in the sidebar, and **FP-2026-0005**: a real health centre loaded from published reports.
>
> The first request can take about 50 seconds if the free server was asleep. The shared demo restores itself after
> 20 idle minutes, and **Reset demo data** in the sidebar does it immediately.

FieldProof is a delivery-assurance platform for public and donor-funded projects. It keeps three records for every
milestone apart: **what the contractor reported**, **what independent monitors observed** and **what a person verified**.
It then holds payment until the evidence supports it.

| | |
|---|---|
| **Live app** | https://fieldproof-zeta.vercel.app (one click, no sign-up, all data simulated) |
| **Public site page** (what the QR sign at a site opens) | https://fieldproof-zeta.vercel.app/p/FP-2026-0002 |
| **API** | https://fieldproof-api-n6zo.onrender.com/docs (free plan: the first request after a while can take ~50 s) |
| **Pitch deck** | [docs/FieldProof_pitch_deck.pdf](docs/FieldProof_pitch_deck.pdf) |
| **Demo video (2 min)** | [docs/FieldProof_demo_2min.mp4](docs/FieldProof_demo_2min.mp4), or the [full 2½-minute version](docs/FieldProof_demo.mp4): narrated walkthrough with the verdict, alerts, payment memo, a WhatsApp report in Pidgin, five languages and a real project |
| **Product requirements** | [prd.md](prd.md) |

> Every organisation, person, place and figure in the demo is **fictional and labelled as simulated data**: in the UI,
> the PDF reports, the site signs and the public pages. The one exception is FP-2026-0005, a real project, which is
> labelled *from the public record*, cites its sources and is not treated as verified.

![Landing page](docs/screenshots/01-landing.png)

---

## The problem

Payment for public works follows the **progress certificate**. The people who write the certificate are the ones paid for progress.
Independent checks exist, but they arrive months after the money has gone.

| Finding | Figure | Source |
|---|---|---|
| Abandoned federal projects (Presidential Projects Assessment Committee, 2011) | **11,886** projects, ~**₦7.78trn** to complete | [The Guardian (Nigeria)](https://guardian.ng/news/senate-moves-to-probe-11-856-abandoned-projects-across-nigeria/), Senate debate 2024 |
| 2024 federal capital projects with evidence of delivery (BudgIT Tracka) | only **~52%** | BusinessDay, "Report finds only 52% of FG's 2024 capital projects completed" |
| Projects "delivered" on paper only | **92 projects, ₦15.07bn** | [Vanguard, Feb 2026](https://www.vanguardngr.com/2026/02/budgit-uncovers-92-fraudulent-projects/) |
| Constituency projects, Jan 2020 – Jun 2021 | 1,308 of 3,265 completed; **643 not started**; 774 with no stated location | Nairametrics, 16 Feb 2022 |
| ICPC CEPTI tracking, phase 6 | 1,721 projects; officials found **colluding with contractors**; ≥ ₦2bn recovered | [ICPC](https://icpc.gov.ng), Nairametrics, 20 Nov 2024 |
| Primary health centres (the demo's sector) | ~**20%** of 30,000+ fully functional; in a 6-state audit only **29%** of "revitalised" PHCs met the benchmark | SOFPON via AllAfrica (Nov 2026); BudgIT PHC Accountability Report |

**Evidence that changed the design.** Studies of abandoned projects in Edo and Enugu States list *late payment of
certificates* among the main causes of abandonment. Contractors' associations say about ₦150bn is owed. A tool that only
holds money back could make that worse. So the release gate also says **release now** once work is verified. The impact model
reports the honest contractor's extra wait as a cost, and the sensitivity table shows how inspection frequency trades
that wait against inspection cost.

## What FieldProof does

| Capability | How it works |
|---|---|
| **Three records, never merged** | Reported, observed and verified progress stay separate on every screen, report and AI answer. Disbursement % is never treated as physical %. |
| **Payment release gate** | For each milestone: *release*, *partial* or *hold*, with the blockers listed and each one linked to its record. Only human-verified work supports a release. A payment above the evidence-backed amount is refused (`409 payment_gate`) unless someone gives a written override reason, which is audited. |
| **Inspections expire** | Sites change. Confidence in an inspection halves every 30 days. After 60 days it no longer supports releasing unverified claims: the gate holds and rule R9 asks for a fresh inspection. |
| **Community as a sensor** | A printable **QR site sign** opens a public page showing what was paid and what was built. Anyone nearby can report what they see, anonymously by default, with an optional photo and location. A report becomes evidence only when an *independent* reviewer accepts it. The contractor cannot dismiss reports about its own work, and a dismissal needs a reason. |
| **Contractor track records** | Every inspection adds to a value-weighted record of how much of each firm's claimed work was confirmed. It appears on `/contractors`, on each project, and when a contractor is chosen for a new project. |
| **Nine explainable rules + AI signals** | GPS far from the site, reused photos (perceptual hash, across projects), claims ahead of inspections, payments ahead of evidence, unlinked payments, missing evidence, handover without a certificate, no utilisation check, stale inspection. Each finding states its basis. AI findings are labelled signals, capped at medium severity. |
| **Investigation assistant** | Answers are typed as verified fact, reported claim, missing information or recommendation, and every statement cites the record IDs it relies on. Uncited "facts" are downgraded. |
| **Voice notes in local languages** | A field officer speaks Hausa, Yoruba, Igbo, Pidgin or English. Whisper transcribes it and an LLM drafts a structured inspection for a person to confirm. |
| **Tamper-evident** | Files are content-addressed (SHA-256). The audit trail is hash-chained. Every PDF report carries a QR code, and anyone can check it on `/verify` (the file is hashed in the browser and never uploaded). |
| **Built for the field** | Works offline: submissions queue on the phone and are safe to retry. The layout works on mobile. Each site has a satellite view. |
| **One call per project** | Every project gets a plain verdict, worked out on the server: *Hold further payment*, *Check before paying*, *Ready to release*, *Evidence supports payments* or *Awaiting first inspection*, with the next steps to take. |
| **Alerts** | When a project's call gets worse (for example a payment goes out ahead of the evidence and it turns to *Hold*), the funder and the owner get an alert in FieldProof, and by email, WhatsApp or a team-chat webhook when those are set up. |
| **Payment memo to sign** | One A4 page for the person approving a payment: the verdict, the amount the evidence supports per milestone, the reasons, a decision box and signature lines. It carries a QR code and is registered, so `/verify` can check it like any report. |
| **Reports by WhatsApp or SMS** | No smartphone needed. A resident texts `FP-2026-0002 no builders this week` (English, Pidgin or Hausa). The message is filed against the project, the category is guessed, the phone number is stored only as a keyed hash, and the sender gets a reply. It goes through the same independent review as web reports. |
| **Public page in five languages** | The site page and report form are in English, Hausa, Yorùbá, Igbo and Nigerian Pidgin. |
| **A real project** | FP-2026-0005, Kaida Sabo Primary Health Centre (FCT), is loaded from the public record with linked sources (BudgIT Tracka, SaharaReporters). It is marked *awaiting first inspection*: nothing about it is treated as verified. |
| **Trend and forecast** | Reported, observed, verified and paid lines over time against the planned curve. Completion is forecast from the independently observed rate, never from claims. |

| | |
|---|---|
| ![Assurance position](docs/screenshots/03-assurance-position.png) | ![Release gate](docs/screenshots/04-release-gate.png) |
| ![Community reports](docs/screenshots/07-community-reports.png) | ![Contractor records](docs/screenshots/08-contractor-records.png) |

<p>
<img src="docs/screenshots/10-mobile-public-page.png" width="220" alt="Public site page on a phone">
<img src="docs/screenshots/11-mobile-report-form.png" width="220" alt="Report form on a phone">
<img src="docs/screenshots/12-mobile-field-capture.png" width="220" alt="Field capture on a phone">
</p>

## Impact (simulated model)

[backend/app/simulate.py](backend/app/simulate.py) replays the **same** portfolio twice: 40 projects over 18 months, in 10
random worlds. One run pays on the contractor's certificate; the other pays only for independently verified work,
inspecting every 2 months. Contractors, stalls and abandonments are identical in both runs, so the only difference is the payment rule.
The live numbers are at `GET /api/public/impact` and on the landing page.

| Mean of 10 worlds | Pay on certificate | FieldProof gate | Change (range) |
|---|---|---|---|
| Money paid ahead of physical work, on average | ₦339.7m | ₦16.9m | −95% (−98% to −93%) |
| Paid for work never done on abandoned projects | ₦214.2m | ₦18.7m | −92% (−97% to −87%) |
| Months from a site being abandoned to someone noticing | 7.2 | 1.6 | −76% (−86% to −40%) |
| **Cost:** extra wait for an honest contractor's payment | — | +1.2 months | |
| **Cost:** independent inspections | — | ₦50.2m | |

- **Return:** 3.9× the inspection cost is not paid out for work that was never done (range 0× to 9.7× across worlds).
- **Where it does not pay:** if no contractor over-reports, inspections return **0×**. The gain grows with the share of over-reporters: 5% gives 1.3×, 12% gives 3.9×, 30% gives 6.6×. So FieldProof belongs where over-reporting is a real risk, and the research above shows that it is in Nigerian public works.
- **Cadence:** monthly inspection cuts the honest wait to 0.85 months but nearly doubles the cost (₦97.6m). Six-monthly inspection is cheap but takes 4.2 months to notice an abandoned site.
- **Assumptions:** 12% of contractors heavily over-report (30–50 points) and stall often; 25% run 10–20 points ahead; inspections have ±5-point error and cost ₦180k each. These are illustrative assumptions, not measurements, and a pilot must calibrate them.

![Impact model](docs/screenshots/09-impact-model.png)

## Try it: the 3-minute story

Open the live app and click **Take the 3-minute guided tour**. It switches roles for you. Or follow these steps:

1. **Portfolio (Amaka, funder).** The healthcare centre reports 80% complete. Inspectors observed 35%, 20% is verified, and 74% of the contract has been paid. ₦41.5m has been paid ahead of verified work.
2. **Project → Overview.** The assurance position, the release gate (4 milestones on hold, each with its blockers), the timeline showing 73.7% paid before the first inspection, and the forecast 447 days late. Inspection confidence is shown decaying. The contractor's track record shows 62% of claimed work confirmed.
3. **Discrepancies.** 13 findings, including a roofing photo reused from another project and contractor GPS 3.9 km from the site.
4. **Investigate.** Ask *"Explain which records contradict one another"*. Every statement cites its records.
5. **Community.** A resident reported "no roof, no builders for three weeks" from the QR page, and an independent verifier accepted it as evidence. Two more reports are waiting for review. Download the **QR site sign**.
6. **Public page.** Open `/p/FP-2026-0002` on a phone and send a report as a resident would.
7. **Contractor records.** Gombe Civil Works shows 100% of claimed work confirmed, Tri-Star 81% and Sahel BuildWorks 62%.
8. **Report.** Download the assurance PDF, then drop it on `/verify` to check that it is genuine.
9. **Payment memo.** On the project, click **Payment memo to sign (PDF)**: the one page an approver signs.
10. **Alerts.** The sidebar's **Alerts** shows the project that turned to *Hold*.
11. **Phone report.** On **Community**, send a test WhatsApp or SMS report in Pidgin and see it arrive with a WhatsApp badge.
12. **Languages.** Open the public page and switch to Hausa, Yorùbá, Igbo or Pidgin.
13. **Real project.** Open FP-2026-0005 to see a real health centre with its published sources, waiting for a first inspection.

Anyone can **Reset demo data** from the sidebar, so feel free to try things.

## Architecture

```mermaid
flowchart LR
  subgraph Field
    FO[Field officer<br/>offline outbox, voice notes]
    C[Contractor<br/>progress reports]
    P[Public via QR sign<br/>community reports]
  end
  subgraph API[FastAPI on Render]
    EV[Evidence store<br/>SHA-256, EXIF, dHash]
    R[Rule engine R1-R9<br/>+ AI signals]
    G[Release gate<br/>+ forecast]
    A[(Hash-chained<br/>audit trail)]
    AI[Groq / Claude<br/>cited answers, vision, Whisper]
  end
  W[Next.js on Vercel<br/>funder, verifier, monitor]
  FO --> EV
  C --> EV
  P -->|reviewed before use| EV
  EV --> R --> G
  R --> A
  G --> W
  AI -.signals only.-> R
  W -->|human decisions| A
```

## Run it locally

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
# Backend (FastAPI, port 8000)
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv -r requirements.txt
.venv/Scripts/python seed.py            # macOS/Linux: .venv/bin/python; wipes local data and seeds the demo
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# Frontend (Next.js, port 3000)
cd frontend
npm install
npm run dev                             # NEXT_PUBLIC_API_URL defaults to http://localhost:8000
```

Demo accounts (password `fieldproof-demo`):

| Account | Role |
|---|---|
| amaka@northbridge.demo | Portfolio Manager, funder |
| ibrahim@sahelbuild.demo | Project Manager, contractor |
| grace@sentinel.demo | Field Officer, independent monitor |
| daniel@clearview.demo | Independent Verifier, assurance firm |
| admin@northbridge.demo | Organisation Admin, funder |
| admin@gombecivil.demo, admin@tristar.demo | Contractor admins (borehole, feeder road) |

**AI (optional).** Put `GROQ_API_KEY=` in `backend/.env`. The defaults are `openai/gpt-oss-120b` for text, `qwen/qwen3.8-27b` for photos and
`whisper-large-v3` for voice. To use Claude instead, set `FIELDPROOF_AI_PROVIDER=claude` and sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`).
Without credentials the app runs in **rules mode**, and every answer still cites its records.

**Settings.** `FIELDPROOF_DEMO_RESET=on` lets `.demo` accounts restore the seed. `FIELDPROOF_PUBLIC_URL` sets the base URL for
QR codes. Rule thresholds, including the inspection half-life and stale limit, can be edited under Organisation → Discrepancy rules.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q      # 23 tests
```

They cover the PRD §19 acceptance criteria:

- separated progress figures
- all seeded discrepancies detected
- attribution
- separation of duties
- idempotent offline sync
- audited resolution
- cited AI answers
- PDF/CSV exports
- tenant isolation

They also cover the features added beyond the PRD:

- the release gate and its audited override
- report verification
- the timeline forecast
- inspection decay, and the R9 hold and auto-clear
- the public page, which exposes no personal data
- community report consent, separation of duties and acceptance into evidence
- the site sign
- contractor track records
- the impact model and the reset guard
- server-side verdicts and alerts when a verdict gets worse
- reports by WhatsApp and SMS
- the payment memo
- the real public-record project

## API (main endpoints)

| Endpoint | Purpose |
|---|---|
| `GET /api/projects/{id}` | Project with state: progress, finance, measures (incl. inspection freshness), milestones, release gate |
| `POST /api/projects/{id}/evidence` | Submit evidence (multipart; idempotent via `client_submission_id`) |
| `POST /api/evidence/{id}/decisions` | Human verification decision (separation of duties enforced) |
| `POST /api/projects/{id}/financial-records` | Record a payment; `409 payment_gate` above the evidence-backed cap unless `override_reason` |
| `POST /api/projects/{id}/assistant` | Investigation assistant, typed and cited statements |
| `GET /api/projects/{id}/report.pdf` · `POST /api/public/reports/check` | Verifiable report, public hash check |
| `GET /api/public/projects/{ref}` · `POST /api/public/projects/{ref}/reports` | Public site page, community report (rate-limited) |
| `POST /api/community-reports/{id}/triage` | Accept as evidence or dismiss (independent organisations only) |
| `GET /api/projects/{id}/site-sign.pdf` | Printable A4 sign with QR code |
| `GET /api/contractors` | Contractor track records over visible projects |
| `GET /api/alerts` · `POST /api/alerts/{id}/read` | Alerts when a project's call gets worse, and which channels are set up |
| `GET /api/projects/{id}/payment-memo.pdf` | One-page payment decision memo with QR, registered for `/verify` |
| `POST /api/inbound/whatsapp` · `POST /api/inbound/sms` | Twilio webhook (or JSON `{from, body}`) for community reports by phone |
| `GET /api/public/impact` | Simulated impact model, sensitivity |
| `POST /api/demo/reset` | Restore the demo (only with `FIELDPROOF_DEMO_RESET=on`, `.demo` accounts) |

Full interactive docs are at `/docs`.

## Safety and limits

- **No fraud score.** FieldProof records inconsistencies for people to investigate. Every finding says it is not a finding of misconduct, and severity comes from documented rules, never from AI confidence.
- **People decide.** Only human decisions count as verified. AI output is labelled and cited. Contractors and implementers cannot verify their own work, file "independent" inspections, or triage complaints about themselves.
- **Community reports** are anonymous by default. Names and contacts are kept only with explicit consent and never shown publicly. IP addresses are stored only as a keyed hash, for rate limiting. Public pages are opt-in for each project and show no evidence files or discrepancy details.
- **Known limits:**
  - The impact model's parameters are assumptions.
  - Inspector error is modelled as random, not collusive.
  - SQLite and the free Render plan reset data on restart.
  - Auth is built-in (PBKDF2 and HMAC tokens), not an identity provider.
  - The audit chain is not yet anchored to an external timestamp service.

## Roadmap

1. **Pilot with one funder and one state:** calibrate the model on real inspection reports and payment vouchers, and measure override rates.
2. **Live WhatsApp/SMS number and USSD** for community reports. The intake is built; it needs a Twilio (or local aggregator) number.
3. **External anchoring** of the audit-chain head (public timestamping), so reports stay verifiable even if FieldProof is offline.
4. **Integrations:** read payments from IFMIS/GIFMIS exports, and publish to Open Contracting (OCDS) data.
5. **Satellite change detection** between inspections, to rank which sites to visit next.

## Deployment

- **API on Render** from [render.yaml](render.yaml) (free plan). The start command seeds the demo only when the database is empty, and `FIELDPROOF_DEMO_RESET=on` is set.
- **Keep-alive:** the API pings its own `/api/health` every 10 minutes, and [.github/workflows/keepalive.yml](.github/workflows/keepalive.yml) pings it from GitHub Actions as a backup.
- **Optional channels:** email, WhatsApp/SMS and webhook settings are listed in [backend/.env.example](backend/.env.example). Without them, alerts stay in-app and the phone numbers are not shown.
- **Frontend on Vercel:** root `frontend`, with `NEXT_PUBLIC_API_URL` set to the Render URL.
- **Screenshots:** `uv run --with playwright python scripts/screenshots.py` against a running app.
- **Pitch deck:** `uv run --with playwright python scripts/render_deck.py` renders `docs/deck/deck.html` to the PDF (run the screenshots first).
- **Demo video:** `uv run --with playwright --with edge-tts python scripts/make_demo_video.py [web_url]` records the walkthrough (`FIELDPROOF_VIDEO=short` for the 2-minute cut), adds a voiceover (ElevenLabs when `ELEVENLABS_API_KEY` is set, otherwise Microsoft en-NG voices; clips are cached) and writes the MP4 with burned-in captions, with a spotlight on what is being described. Needs ffmpeg.

## Team

_Add team members here._

## Layout

```
backend/   FastAPI app (app/), seed.py, tests/
frontend/  Next.js 16 app router UI (src/app, src/components, src/lib)
scripts/   screenshots, deck and demo-video tooling
docs/      deck, video, screenshots
prd.md     product requirements
```
