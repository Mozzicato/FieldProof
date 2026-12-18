"""Seed the PRD §12 demonstration scenario (SIMULATED DATA).

Everything is created through the public API, so the audit trail, rule engine
and provenance behave exactly as in real use.

    python seed.py            # wipe local DB + storage and seed
    python seed.py --keep     # seed on top of existing data
"""
import io
import json
import os
import random
import shutil
import sys
from pathlib import Path

os.environ.setdefault("FIELDPROOF_AI", "off")  # seeding is deterministic; AI runs live in the demo
os.environ["FIELDPROOF_ALERT_SCAN"] = "off"  # no alerts for half-built states; one baseline check runs at the end

BASE = Path(__file__).resolve().parent

if "--if-empty" in sys.argv:  # used on hosted start-up: seed only a fresh database
    from sqlalchemy import inspect, select

    from app.db import SessionLocal, engine
    from app.models import Organisation
    if inspect(engine).has_table("organisations"):
        with SessionLocal() as s:
            if s.scalar(select(Organisation).limit(1)):
                print("Database already has data; skipping seed.")
                sys.exit(0)
    sys.argv.append("--keep")

if "--keep" not in sys.argv:
    for p in (BASE / "fieldproof.db", BASE / "fieldproof.db-wal", BASE / "fieldproof.db-shm"):
        p.unlink(missing_ok=True)
    shutil.rmtree(BASE / "storage", ignore_errors=True)

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)
PW = "fieldproof-demo"

SITE = (10.26540, 7.85210)        # fictional site, Tudun Alheri
SCHOOL_SITE = (10.31120, 7.90480)  # second fictional project


def ok(r):
    if r.status_code >= 400:
        raise SystemExit(f"{r.request.method} {r.request.url} -> {r.status_code}: {r.text}")
    return r.json()


def login(email):
    s = ok(c.post("/api/auth/login", json={"email": email, "password": PW}))
    return {"Authorization": f"Bearer {s['token']}"}


# ---------------------------------------------------------------- synthetic site photographs

def photo(stage: str, seed: int, label: str) -> bytes:
    rnd = random.Random(seed)
    W, H = 960, 640
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H // 2):  # sky
        t = y / (H / 2)
        d.line([(0, y), (W, y)], fill=(int(150 + 60 * t), int(185 + 40 * t), int(220 + 20 * t)))
    d.rectangle([0, H // 2, W, H], fill=(168, 120, 78))  # laterite soil
    for _ in range(1800):
        x, y = rnd.randrange(W), rnd.randrange(H // 2, H)
        v = rnd.randint(-25, 25)
        d.point((x, y), fill=(168 + v, 120 + v, 78 + v))
    for i in range(rnd.randint(3, 6)):  # trees on horizon
        x = rnd.randrange(W)
        d.ellipse([x - 40, H // 2 - 70, x + 40, H // 2 + 5], fill=(58 + rnd.randint(0, 30), 96, 52))
    gx0, gx1, gy = 220, 760, 470
    if stage in ("foundation", "columns", "structure", "roofed", "school_roof"):
        d.rectangle([gx0, gy, gx1, gy + 30], fill=(150, 150, 146))  # slab
    if stage in ("columns", "structure", "roofed", "school_roof"):
        n = 7
        for i in range(n):
            x = gx0 + i * (gx1 - gx0) // (n - 1)
            top = 250 if stage != "columns" or i < 4 else 400
            d.rectangle([x - 9, top, x + 9, gy], fill=(140, 140, 136))
        if stage == "columns":
            d.rectangle([gx0, 340, gx0 + 3 * (gx1 - gx0) // 6, 470], fill=(186, 104, 70))  # partial blockwork
            for yy in range(340, 470, 16):
                d.line([(gx0, yy), (gx0 + 3 * (gx1 - gx0) // 6, yy)], fill=(150, 84, 58))
    if stage in ("structure", "roofed", "school_roof"):
        d.rectangle([gx0, 250, gx1, gy], fill=(196, 112, 74))
        for yy in range(250, gy, 16):
            d.line([(gx0, yy), (gx1, yy)], fill=(160, 90, 60))
        for wx in (290, 430, 570, 690):
            d.rectangle([wx, 320, wx + 50, 380], fill=(40, 48, 56))
    if stage in ("roofed", "school_roof"):
        roof = (120, 128, 138) if stage == "roofed" else (52, 92, 140)
        d.polygon([(gx0 - 40, 255), (W // 2, 150), (gx1 + 40, 255)], fill=roof)
        for k in range(0, 600, 22):
            d.line([(gx0 - 40 + k, 255), (W // 2 + (k - 300) // 6, 150)], fill=tuple(max(0, v - 25) for v in roof))
    if stage == "cleared":
        for _ in range(6):
            x = rnd.randrange(150, 800)
            d.rectangle([x, 470, x + 40, 520], outline=(240, 240, 240), width=2)  # setting-out pegs
    if stage == "interior_empty":
        img = Image.new("RGB", (W, H), (205, 200, 190))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 420, W, H], fill=(150, 146, 140))
        d.rectangle([380, 140, 580, 420], fill=(120, 96, 70))  # doorway
        for _ in range(900):
            x, y = rnd.randrange(W), rnd.randrange(H)
            d.point((x, y), fill=(190 + rnd.randint(-15, 15),) * 3)
    d.rectangle([0, H - 34, W, H], fill=(0, 0, 0))
    d.text((12, H - 26), f"SIMULATED  |  {label}", fill=(255, 210, 120))
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=86)
    return buf.getvalue()


def reencode(jpeg: bytes) -> bytes:
    """Recompress + slight resize: byte-different, perceptually identical (a reused photo)."""
    im = Image.open(io.BytesIO(jpeg)).resize((900, 600))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=70)
    return buf.getvalue()


def contract_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    cv = canvas.Canvas(buf, pagesize=A4)
    lines = [
        "SIMULATED DOCUMENT - FICTIONAL DEMONSTRATION",
        "CONTRACT AGREEMENT No. NBDF/PHC/2026/014",
        "Between: Kanem Community Health Initiative (Employer's Agent for Northbridge Development Fund)",
        "And: Sahel BuildWorks Ltd (Contractor)",
        "Works: Construction of a Rural Primary Healthcare Centre, Tudun Alheri",
        "Contract Sum: NGN 95,000,000 (Ninety-Five Million Naira)",
        "Date of Agreement: 2026-03-02. Commencement: 2026-03-16. Completion: 2026-11-30.",
        "Clause 7 - Payment Schedule (payment against certified milestones):",
        "  7.1 Mobilisation and site preparation: NGN 14,250,000",
        "  7.2 Foundation: NGN 14,250,000",
        "  7.3 Structural completion: NGN 23,750,000",
        "  7.4 Roofing and external works: NGN 14,250,000",
        "  7.5 Electrical and plumbing installation: NGN 9,500,000",
        "  7.6 Equipment installation: NGN 9,500,000",
        "  7.7 Final inspection and handover: NGN 9,500,000",
        "Clause 8 - No payment shall be released without certification of the corresponding milestone.",
        "Clause 9 - Structural works require an inspection report by a registered structural engineer.",
    ]
    y = 800
    for ln in lines:
        cv.setFont("Helvetica-Bold" if ln.startswith(("CONTRACT", "SIMULATED")) else "Helvetica", 10)
        cv.drawString(50, y, ln)
        y -= 18
    cv.showPage()
    cv.save()
    return buf.getvalue()


# ---------------------------------------------------------------- organisations and users

def register(org, otype, name, email):
    s = ok(c.post("/api/auth/register", json={"org_name": org, "org_type": otype, "name": name, "email": email, "password": PW}))
    return s["org"]["id"], {"Authorization": f"Bearer {s['token']}"}


def invite(h, name, email, role):
    ok(c.post("/api/organisation/members", headers=h, json={"name": name, "email": email, "role": role, "temp_password": PW}))


print("Registering organisations ...")
funder, h_fadmin = register("Northbridge Development Fund", "funder", "Funder Admin", "admin@northbridge.demo")
invite(h_fadmin, "Amaka Obi", "amaka@northbridge.demo", "portfolio_manager")
impl, h_iadmin = register("Kanem Community Health Initiative", "implementer", "KCHI Admin", "admin@kchi.demo")
invite(h_iadmin, "Tunde Bello", "tunde@kchi.demo", "project_manager")
contr, h_cadmin = register("Sahel BuildWorks Ltd", "contractor", "Sahel Admin", "admin@sahelbuild.demo")
invite(h_cadmin, "Ibrahim Musa", "ibrahim@sahelbuild.demo", "project_manager")
mon, h_madmin = register("Sentinel Field Monitoring", "monitor", "Sentinel Admin", "admin@sentinel.demo")
invite(h_madmin, "Grace Eze", "grace@sentinel.demo", "field_officer")
assur, h_aadmin = register("Clearview Assurance Partners", "assurance", "Clearview Admin", "admin@clearview.demo")
invite(h_aadmin, "Daniel Adeyemi", "daniel@clearview.demo", "verifier")
invite(h_aadmin, "Zainab Lawal", "zainab@clearview.demo", "verifier")

H_PM = login("amaka@northbridge.demo")
H_CON = login("ibrahim@sahelbuild.demo")
H_FO = login("grace@sentinel.demo")
H_VER = login("daniel@clearview.demo")


def evidence(h, pid, meta, files=()):
    return ok(c.post(f"/api/projects/{pid}/evidence", headers=h, data={"meta": json.dumps(meta)},
                     files=[("files", (n, b, "image/jpeg")) for n, b in files]))


def near(pt, dm=40):
    rnd = random.Random(dm + int(pt[0] * 1000))
    return pt[0] + rnd.uniform(-1, 1) * dm / 111_000, pt[1] + rnd.uniform(-1, 1) * dm / 111_000


# ---------------------------------------------------------------- project B (context for duplicate detection)

print("Creating comparison project ...")
school = ok(c.post("/api/projects", headers=H_PM, json={
    "name": "Rehabilitation of Two-Classroom Block, Kofar Gari Primary School", "category": "Education infrastructure",
    "description": "Roof replacement and rehabilitation of a two-classroom block.", "funding_ref": "NBDF-EDU-2025-031",
    "contract_ref": "NBDF/EDU/2025/031", "funder_org_id": funder, "implementer_org_id": impl, "contractor_org_id": contr,
    "monitor_org_id": mon, "assurance_org_id": assur, "approved_budget": 18_000_000, "contract_value": 17_200_000,
    "location_name": "Kofar Gari (fictional)", "lat": SCHOOL_SITE[0], "lng": SCHOOL_SITE[1], "planned_start": "2025-10-01",
    "expected_completion": "2026-04-30", "approved_scope": "Replace roof covering and trusses; repair walls, doors and windows.",
    "objectives": "Safe classrooms for 160 pupils.", "expected_beneficiaries": "160 pupils, 6 teachers",
    "lifecycle_stage": "completed_handover", "is_simulated": True}))
sm = ok(c.post(f"/api/projects/{school['id']}/milestones", headers=H_PM, json={
    "name": "Roof replacement", "weight_pct": 100, "payment_amount": 17_200_000, "required_evidence": ["Roofing photographs"]}))
school_roof = photo("school_roof", 11, "Kofar Gari school block, new roof")
ev_school = evidence(H_FO, school["id"], {"kind": "field_inspection", "milestone_id": sm["id"], "observed_pct": 100,
                                          "description": "New roof installed on the classroom block; trusses and sheets in place.",
                                          "satisfies": ["Roofing photographs"], "lat": near(SCHOOL_SITE)[0], "lng": near(SCHOOL_SITE)[1],
                                          "captured_at": "2026-04-22T10:14:00"}, [("kofar-gari-roof.jpg", school_roof)])
evidence(H_CON, school["id"], {"kind": "contractor_report", "milestone_id": sm["id"], "claimed_pct": 100,
                               "description": "Roof replacement complete.", "lat": SCHOOL_SITE[0], "lng": SCHOOL_SITE[1]})
ok(c.post(f"/api/projects/{school['id']}/financial-records", headers=H_PM, json={
    "record_type": "payment", "amount": 17_200_000, "record_date": "2026-05-06", "reference": "PV-0388",
    "description": "Final payment on certified completion", "milestone_id": sm["id"],
    "override_reason": "Historical payment certified by the supervising engineer before FieldProof onboarding."}))
ok(c.post(f"/api/evidence/{ev_school['id']}/decisions", headers=login("daniel@clearview.demo"), json={
    "decision": "verified", "verified_pct": 100, "notes": "Roof visible and complete; location consistent.",
    "checks": {"belongs_to_project": True, "location_matches": True, "supports_milestone": True,
               "conflicts_previous": False, "sufficiently_clear": True, "physical_inspection_needed": False}}))
cert = ok(c.post(f"/api/projects/{school['id']}/documents", headers=H_PM, data={"kind": "handover_certificate"},
                 files={"file": ("handover-certificate-kofar-gari.txt",
                                 b"SIMULATED DOCUMENT\nHandover certificate: two-classroom block handed to Kofar Gari "
                                 b"Primary School / LGEA on 2026-05-12.", "text/plain")}))
ok(c.post(f"/api/projects/{school['id']}/handovers", headers=H_PM, json={
    "handover_date": "2026-05-12", "receiving_institution": "Kofar Gari Primary School (LGEA)", "document_id": cert["id"]}))
ok(c.post(f"/api/projects/{school['id']}/utilisation-checks", headers=login("grace@sentinel.demo"), json={
    "check_date": "2026-09-15", "operational_status": "operational",
    "observations": "Both classrooms in use; 152 pupils on register.", "maintenance_issues": "One gutter loose.",
    "beneficiary_feedback": "Head teacher reports no leaks during the rainy season."}))

# ---------------------------------------------------------------- the demonstration project (PRD §12)

print("Creating demonstration project ...")
proj = ok(c.post("/api/projects", headers=H_PM, json={
    "name": "Construction of a Rural Primary Healthcare Centre, Tudun Alheri",
    "category": "Health infrastructure",
    "description": "New-build primary healthcare centre with consulting rooms, maternity ward, pharmacy and solar power.",
    "funding_ref": "NBDF-HLT-2026-014", "contract_ref": "NBDF/PHC/2026/014",
    "funder_org_id": funder, "implementer_org_id": impl, "contractor_org_id": contr, "monitor_org_id": mon, "assurance_org_id": assur,
    "currency": "NGN", "approved_budget": 100_000_000, "contract_value": 95_000_000,
    "location_name": "Tudun Alheri, rural LGA (fictional)", "lat": SITE[0], "lng": SITE[1], "site_radius_m": 250,
    "planned_start": "2026-03-16", "expected_completion": "2026-11-30",
    "approved_scope": ("Construct a 6-room primary healthcare centre (approx. 420 m2): two consulting rooms, 4-bed maternity ward, "
                       "delivery room, pharmacy and records room; roofing; electrical (solar) and plumbing installation; "
                       "supply and installation of listed medical equipment; external works; inspection and handover to the "
                       "LGA Primary Health Care Department."),
    "objectives": "Provide primary and maternal healthcare within 5 km for communities currently 28 km from the nearest facility.",
    "expected_beneficiaries": "Approx. 12,000 residents across 7 villages; ~450 births per year.",
    "lifecycle_stage": "in_execution", "is_simulated": True}))
PID = proj["id"]

print("Uploading contract and defining milestones ...")
contract_doc = ok(c.post(f"/api/projects/{PID}/documents", headers=H_PM, data={"kind": "contract"},
                         files={"file": ("NBDF-PHC-2026-014-contract.pdf", contract_pdf(), "application/pdf")}))

MS = [
    ("Site preparation", 5, 14_250_000, ["Site clearance photographs", "Setting-out survey"], "2026-04-10"),
    ("Foundation construction", 15, 14_250_000, ["Foundation photographs", "Concrete cube test results"], "2026-05-20"),
    ("Structural completion", 25, 23_750_000, ["Structural photographs", "Structural inspection report"], "2026-07-31"),
    ("Roofing and external works", 15, 14_250_000, ["Roofing photographs"], "2026-08-31"),
    ("Electrical and plumbing installation", 15, 9_500_000, ["Installation photographs", "Electrical test certificate"], "2026-09-30"),
    ("Equipment installation", 15, 9_500_000, ["Equipment installation evidence", "Equipment delivery notes"], "2026-10-31"),
    ("Inspection and handover", 10, 9_500_000, ["Final inspection report", "Handover certificate"], "2026-11-30"),
]
mids = []
for name, w, pay, req, due in MS:
    m = ok(c.post(f"/api/projects/{PID}/milestones", headers=H_PM, json={
        "name": name, "weight_pct": w, "payment_amount": pay, "required_evidence": req, "due_date": due,
        "completion_criteria": f"{name} complete to approved drawings and specification; supporting evidence submitted.",
        "deliverables": name}))
    mids.append(m["id"])

print("Recording financial records (manual + CSV import) ...")
ok(c.post(f"/api/projects/{PID}/financial-records", headers=H_PM, json={
    "record_type": "budget_approval", "amount": 100_000_000, "record_date": "2026-01-20", "reference": "NBDF-BOARD-2026-02",
    "description": "Board approval of project budget"}))
ok(c.post(f"/api/projects/{PID}/financial-records", headers=H_PM, json={
    "record_type": "contract_award", "amount": 95_000_000, "record_date": "2026-03-02", "reference": "NBDF/PHC/2026/014",
    "description": "Contract awarded to Sahel BuildWorks Ltd", "source_document_id": contract_doc["id"]}))
payments_csv = """record_type,amount,record_date,reference,description,milestone
payment,14250000,2026-03-20,PV-0412,Mobilisation and site preparation (Clause 7.1),1
payment,14250000,2026-05-28,PV-0533,Foundation (Clause 7.2),2
payment,23750000,2026-08-06,PV-0671,Structural completion (Clause 7.3),3
payment,14250000,2026-09-04,PV-0702,Roofing and external works (Clause 7.4),4
payment,3500000,2026-09-18,PV-0719,Advance - site logistics,
"""
ok(c.post(f"/api/projects/{PID}/financial-records/import", headers=H_PM,
          files={"file": ("payment-vouchers-2026.csv", payments_csv.encode(), "text/csv")}))

print("Contractor progress reports (claiming 80%) ...")
claims = [
    (0, 100, "Site cleared, levelled and set out.", ["Site clearance photographs", "Setting-out survey"], "cleared", SITE),
    (1, 100, "Foundation and ground-floor slab completed. Cube tests passed.", ["Foundation photographs", "Concrete cube test results"], "foundation", SITE),
    (2, 100, "Superstructure complete: columns, beams and blockwork to wall-plate level.", ["Structural photographs"], "structure", SITE),
    (3, 100, "Roofing completed and external works done.", ["Roofing photographs"], None, (10.29640, 7.86780)),  # ~3.7 km off-site
    (4, 100, "Electrical conduits, wiring and plumbing installed.", ["Installation photographs"], "interior_empty", SITE),
    (5, 33, "Equipment delivery in progress.", [], None, SITE),
]
for i, pct, desc, sat, stage, loc in claims:
    files = []
    if stage:
        files = [(f"contractor-ms{i + 1}.jpg", photo(stage, 100 + i, f"Contractor photo - {MS[i][0]}"))]
    if i == 3:
        files = [("roof-completed.jpg", reencode(school_roof))]  # reused photograph from another project
    lat, lng = near(loc, 30)
    evidence(H_CON, PID, {"kind": "contractor_report", "milestone_id": mids[i], "claimed_pct": pct, "description": desc,
                          "satisfies": sat, "lat": lat, "lng": lng, "captured_at": f"2026-{8 + i // 3:02d}-{10 + i:02d}T11:00:00"}, files)

print("Independent field inspection (observing 35%) ...")
inspections = [
    (0, 100, "Site cleared and set out as per drawings. Pegs and boundary visible.", "cleared"),
    (1, 100, "Foundation and slab in place; surface consistent with specification.", "foundation"),
    (2, 60, "Columns complete on ~4 of 7 axes; blockwork about half-way on the east wing; no beams on west wing. "
            "No roof structure. Estimated 60% of structural milestone.", "columns"),
    (3, 0, "No roof trusses or sheets on site. Roofing has not started.", "columns"),
    (4, 0, "No conduits, wiring or plumbing observed; walls incomplete.", None),
    (5, 0, "No medical equipment on site or in storage; contractor could not show delivery notes.", None),
]
insp_ids = []
for i, pct, desc, stage in inspections:
    lat, lng = near(SITE, 25)
    files = [(f"inspection-ms{i + 1}.jpg", photo(stage, 200 + i, f"Field inspection - {MS[i][0]} - G. Eze"))] if stage else []
    e = evidence(H_FO, PID, {"kind": "field_inspection", "milestone_id": mids[i], "observed_pct": pct, "description": desc,
                             "satisfies": [MS[i][3][0]] if pct > 0 else [], "lat": lat, "lng": lng,
                             "captured_at": "2026-11-18T09:30:00", "client_submission_id": f"seed-insp-{i}"}, files)
    insp_ids.append(e["id"])

print("Independent verification of the first two inspections ...")
checks = {"belongs_to_project": True, "location_matches": True, "supports_milestone": True, "conflicts_previous": False,
          "sufficiently_clear": True, "physical_inspection_needed": False}
for k in (0, 1):
    ok(c.post(f"/api/evidence/{insp_ids[k]}/decisions", headers=H_VER, json={
        "decision": "verified", "checks": checks, "verified_pct": 100,
        "notes": "Photographs, GPS and inspection notes are consistent with the milestone."}))

# ---------------------------------------------------------------- two more contractors, for track records

print("Creating track-record projects for two more contractors ...")
gombe, h_gombe = register("Gombe Civil Works Ltd", "contractor", "Gombe Civil Admin", "admin@gombecivil.demo")
tristar, h_tristar = register("Tri-Star Construction Ltd", "contractor", "Tri-Star Admin", "admin@tristar.demo")
H_DAN = login("daniel@clearview.demo")


def mini_project(body, contractor, h_con, milestones, claims, observed, verified, payments, insp_date, site):
    pr = ok(c.post("/api/projects", headers=H_PM, json={
        "funder_org_id": funder, "implementer_org_id": impl, "contractor_org_id": contractor, "monitor_org_id": mon,
        "assurance_org_id": assur, "lat": site[0], "lng": site[1], "is_simulated": True, **body}))
    ids = [ok(c.post(f"/api/projects/{pr['id']}/milestones", headers=H_PM, json={
        "name": n, "weight_pct": w, "payment_amount": pay, "required_evidence": req, "due_date": due,
        "completion_criteria": f"{n} complete to specification."}))["id"] for n, w, pay, req, due in milestones]
    for i, pct in enumerate(claims):
        if pct:
            lat, lng = near(site, 30)
            evidence(h_con, pr["id"], {"kind": "contractor_report", "milestone_id": ids[i], "claimed_pct": pct,
                                       "description": f"{milestones[i][0]}: {pct}% complete.", "satisfies": milestones[i][3],
                                       "lat": lat, "lng": lng, "captured_at": f"{insp_date}T08:00:00"})
    for i, pct in enumerate(observed):
        if pct is None:
            continue
        lat, lng = near(site, 20)
        e = evidence(H_FO, pr["id"], {"kind": "field_inspection", "milestone_id": ids[i], "observed_pct": pct,
                                      "description": f"Independent inspection of {milestones[i][0].lower()}: {pct}% observed.",
                                      "lat": lat, "lng": lng, "captured_at": f"{insp_date}T10:00:00"})
        if verified[i] is not None:
            ok(c.post(f"/api/evidence/{e['id']}/decisions", headers=H_DAN, json={
                "decision": "verified", "checks": checks, "verified_pct": verified[i],
                "notes": "Inspection notes and coordinates are consistent with the milestone."}))
    for i, amount, when, ref, *why in payments:
        ok(c.post(f"/api/projects/{pr['id']}/financial-records", headers=H_PM, json={
            "record_type": "payment", "amount": amount, "record_date": when, "reference": ref,
            "description": f"Payment on verified work: {milestones[i][0]}", "milestone_id": ids[i],
            "override_reason": why[0] if why else ""}))
    return pr


BORE = (10.22100, 7.90100)
bore = mini_project({
    "name": "Solar-Powered Borehole and Water Point, Unguwar Rimi", "category": "Water and sanitation",
    "description": "Motorised borehole with solar pumping, 20,000-litre storage and four water points.",
    "funding_ref": "NBDF-WSH-2026-007", "contract_ref": "NBDF/WSH/2026/007", "approved_budget": 26_000_000,
    "contract_value": 24_000_000, "location_name": "Unguwar Rimi (fictional)", "planned_start": "2026-05-04",
    "expected_completion": "2026-10-30", "approved_scope": "Drill and case a borehole; install solar pump and storage; build four water points.",
    "objectives": "Safe water within 500 m for 2,400 residents.", "expected_beneficiaries": "About 2,400 residents",
    "lifecycle_stage": "completed_handover"}, gombe, h_gombe,
    [("Drilling and casing", 50, 12_000_000, ["Drilling log", "Pump test results"], "2026-06-30"),
     ("Solar pump and storage", 35, 8_400_000, ["Installation photographs"], "2026-09-15"),
     ("Water points and handover", 15, 3_600_000, ["Water point photographs"], "2026-10-30")],
    claims=[100, 100, 100], observed=[100, 100, 100], verified=[100, 100, 100],
    payments=[(0, 12_000_000, "2026-10-28", "PV-0741"), (1, 8_400_000, "2026-10-28", "PV-0742"), (2, 3_600_000, "2026-10-28", "PV-0743")],
    insp_date="2026-10-20", site=BORE)
bcert = ok(c.post(f"/api/projects/{bore['id']}/documents", headers=H_PM, data={"kind": "handover_certificate"},
                  files={"file": ("handover-certificate-unguwar-rimi.txt",
                                  b"SIMULATED DOCUMENT\nHandover certificate: borehole and water points handed to the Unguwar Rimi "
                                  b"WASH committee on 2026-11-02.", "text/plain")}))
ok(c.post(f"/api/projects/{bore['id']}/handovers", headers=H_PM, json={
    "handover_date": "2026-11-02", "receiving_institution": "Unguwar Rimi WASH Committee", "document_id": bcert["id"]}))
ok(c.post(f"/api/projects/{bore['id']}/utilisation-checks", headers=H_FO, json={
    "check_date": "2026-12-08", "operational_status": "operational",
    "observations": "All four water points flowing; queue of about 15 people at 8am.", "maintenance_issues": "",
    "beneficiary_feedback": "Women's group reports the walk for water fell from 40 minutes to under 10."}))

ROAD = (10.30200, 7.81900)
road = mini_project({
    "name": "Feeder Road Culverts and Drainage, Gidan Waya", "category": "Rural roads",
    "description": "Box culverts and lined drainage on 3.2 km of feeder road to the Gidan Waya market.",
    "funding_ref": "NBDF-RDS-2026-022", "contract_ref": "NBDF/RDS/2026/022", "approved_budget": 45_000_000,
    "contract_value": 42_000_000, "location_name": "Gidan Waya (fictional)", "planned_start": "2026-06-01",
    "expected_completion": "2027-01-31", "approved_scope": "Earthworks; three box culverts; lined side drains and laterite surfacing.",
    "objectives": "All-season access to the market for 9 villages.", "expected_beneficiaries": "About 15,000 people in 9 villages",
    "lifecycle_stage": "in_execution"}, tristar, h_tristar,
    [("Earthworks", 40, 16_800_000, ["Earthworks photographs"], "2026-08-31"),
     ("Box culverts", 35, 14_700_000, ["Culvert photographs", "Concrete cube test results"], "2026-11-15"),
     ("Surfacing and drainage", 25, 10_500_000, ["Surfacing photographs"], "2027-01-31")],
    claims=[100, 100, 0], observed=[100, 60, None], verified=[100, 60, None],
    payments=[(0, 16_800_000, "2026-12-06", "PV-0790"), (1, 8_820_000, "2026-12-06", "PV-0791",
                                                     "Board approved paying the verified 60% of the culverts while the claimed remainder is investigated.")],
    insp_date="2026-12-01", site=ROAD)

# ---------------------------------------------------------------- public site pages and community reports

print("Publishing site pages and receiving community reports ...")
for pr in (proj, school, bore, road):
    ok(c.post(f"/api/projects/{pr['id']}/public-page", headers=H_PM, json={"enabled": True}))
roof_ms = mids[3]
lat, lng = near(SITE, 60)
cr1 = ok(c.post(f"/api/public/projects/{proj['ref']}/reports", data={
    "category": "no_work", "lat": lat, "lng": lng,
    "message": "No builders have come to the site for about three weeks. There is no roof. Only one side has walls up to the top."}))
ok(c.post(f"/api/community-reports/{cr1['id']}/triage", headers=H_VER, json={
    "action": "accept", "milestone_id": roof_ms,
    "notes": "Consistent with the 18 Nov field inspection (no roof structure on site)."}))
ok(c.post(f"/api/public/projects/{proj['ref']}/reports", data={
    "category": "other", "name": "Hauwa, community health volunteer", "consent": "true",
    "message": "We were told the clinic will have a delivery bed, fridge for vaccines and solar. Nothing has come. Please check before they say it is finished."}))
from app.db import SessionLocal  # noqa: E402
from app.routes_ops import receive_message, scan  # noqa: E402

with SessionLocal() as s:  # arrives by WhatsApp, through the same path as the messaging webhook
    receive_message(s, "whatsapp", "seed-resident-1", f"{proj['ref']} Today one lorry bring blocks and two men dey work for the east side.")

# ---------------------------------------------------------------- a real project, from the public record only

print("Adding a public-record project (real, cited sources; no FieldProof inspection yet) ...")
real = ok(c.post("/api/projects", headers=H_PM, json={
    "name": "Kaida Sabo Primary Health Centre (renovation)", "category": "Health infrastructure",
    "description": "Renovation of the primary health centre serving Kaida Sabo community, Gwagwalada Area Council, FCT, reported as "
                   "carried out by the FCT Community and Social Development Project (CSDP). Entered from published sources only: "
                   "no budget or contract figures are public, and FieldProof has no inspection of this site yet.",
    "location_name": "Kaida Sabo, Gwagwalada Area Council, FCT (approximate location)", "lat": 8.9417, "lng": 7.0833,
    "site_radius_m": 3000, "lifecycle_stage": "physical_verification", "is_simulated": False, "data_source": "public_record",
    "objectives": "A working primary health centre for Kaida Sabo community.",
    "expected_beneficiaries": "Kaida Sabo community (published estimates differ: over 5,000 to over 12,000 residents)",
    "sources": [
        {"date": "2024-09", "publisher": "BudgIT Tracka", "title": "A befitting Health Care Facility for Kadia Sabo after 5 decades of despair",
         "url": "https://impact.tracka.ng/a-befitting-health-care-facility-for-kadia-sabo-after-2-decades-of-suffering/",
         "finding": "Reports the centre was renovated by the FCT CSDP by September 2024, after community town halls and letters."},
        {"date": "2025-02-02", "publisher": "SaharaReporters",
         "title": "FCT Administration Renovates Dilapidated Primary Health Centre After SaharaReporters' Report, Fails To Equip It",
         "url": "https://saharareporters.com/2025/02/02/fct-administration-renovates-dilapidated-primary-health-centre-after-saharareporters",
         "finding": "Reports the renovated centre was not equipped and had not been opened."},
        {"date": "2026-02", "publisher": "BudgIT Tracka 2024/2025 report, as reported by Politics Nigeria",
         "title": "TRACKA report flags 92 fraudulent projects valued at N15 billion",
         "url": "https://politicsnigeria.com/2026/02/08/shocker-tracka-report-flags-92-fraudulent-projects-valued-at-n15-billion-under-tinubus-govt/",
         "finding": "Lists the Kaida Sabo revitalisation among success stories of citizen engagement."},
    ]}))
for n, w, req in [("Renovation of the building", 60, ["Exterior and interior photographs"]),
                  ("Equipping (beds, delivery, cold chain)", 25, ["Equipment inventory with photographs"]),
                  ("Staffing and opening to patients", 15, ["Staff roster", "Utilisation check"])]:
    ok(c.post(f"/api/projects/{real['id']}/milestones", headers=H_PM, json={
        "name": n, "weight_pct": w, "payment_amount": 0, "required_evidence": req, "completion_criteria": f"{n} confirmed on site."}))

with SessionLocal() as s:  # baseline verdicts: projects that start out needing payments held raise their first alert
    scan(s)

st = ok(c.get(f"/api/projects/{PID}", headers=H_PM))["state"]
d = ok(c.get(f"/api/projects/{PID}/discrepancies", headers=H_PM))
print(f"\nProject {proj['ref']} ({PID}) seeded.")
print(f"  reported {st['progress']['reported_pct']}% | observed {st['progress']['observed_pct']}% | verified {st['progress']['verified_pct']}%")
print(f"  disbursed {st['finance']['disbursed']:,.0f} ({st['finance']['disbursed_pct_of_contract']}% of contract)")
print(f"  {len(d)} discrepancies detected:")
for x in d:
    if x["status"] == "resolved":
        continue
    print(f"   - [{x['severity']}] {x['title']}  ({x['detection_method']})")
print(f"\nDemo logins (password: {PW}):")
for e, r in [("amaka@northbridge.demo", "Portfolio Manager, funder"), ("ibrahim@sahelbuild.demo", "Project Manager, contractor"),
             ("grace@sentinel.demo", "Field Officer, monitor"), ("daniel@clearview.demo", "Independent Verifier"),
             ("admin@northbridge.demo", "Organisation Admin, funder"), ("admin@gombecivil.demo", "Contractor admin (borehole)"),
             ("admin@tristar.demo", "Contractor admin (feeder road)")]:
    print(f"  {e:28} {r}")
