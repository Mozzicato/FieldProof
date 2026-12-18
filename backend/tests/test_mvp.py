"""MVP acceptance tests (PRD §13 / §19), run against the seeded demonstration scenario.

    pytest -q
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fp")
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{(tmp / 'test.db').as_posix()}", "FIELDPROOF_STORAGE": str(tmp / "storage"),
           "FIELDPROOF_AI": "off"}
    subprocess.run([sys.executable, "seed.py", "--keep"], cwd=BACKEND, env=env, check=True, capture_output=True)
    os.environ.update({k: env[k] for k in ("DATABASE_URL", "FIELDPROOF_STORAGE", "FIELDPROOF_AI")})
    sys.path.insert(0, str(BACKEND))
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def h(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": "fieldproof-demo"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def project(client):
    ps = client.get("/api/projects", headers=h(client, "amaka@northbridge.demo")).json()
    return next(p for p in ps if "Healthcare" in p["name"])


def test_progress_kept_separate(project):
    pr = project["progress"]
    assert (pr["reported_pct"], pr["observed_pct"], pr["verified_pct"]) == (80.0, 35.0, 20.0)


def test_seeded_discrepancies_detected(client, project):
    ds = client.get(f"/api/projects/{project['id']}/discrepancies", headers=h(client, "amaka@northbridge.demo")).json()
    open_cats = {d["category"] for d in ds if d["status"] == "open"}
    seeded = {"progress_mismatch", "location_mismatch", "potential_duplicate_evidence", "financial_inconsistency",
              "missing_milestone_evidence"}
    assert seeded <= open_cats
    crit = [d for d in ds if d["severity"] == "critical" and d["status"] == "open"]
    assert crit and "80%" in crit[0]["title"] and "35%" in crit[0]["title"]


def test_evidence_attributed_and_linked(client, project):
    evs = client.get(f"/api/projects/{project['id']}/evidence", headers=h(client, "amaka@northbridge.demo")).json()
    assert evs and all(e["submitter_id"] and e["project_id"] == project["id"] and e["milestone_id"] for e in evs)


def test_contractor_cannot_verify_or_inspect(client, project):
    hc = h(client, "ibrahim@sahelbuild.demo")
    ev = client.get(f"/api/projects/{project['id']}/evidence", headers=hc).json()[0]
    r = client.post(f"/api/evidence/{ev['id']}/decisions", headers=hc, json={"decision": "verified"})
    assert r.status_code == 403
    r = client.post(f"/api/projects/{project['id']}/evidence", headers=hc,
                    data={"meta": '{"kind":"field_inspection","milestone_id":"%s","observed_pct":100}' % ev["milestone_id"]})
    assert r.status_code == 403


def test_idempotent_submission(client, project):
    hf = h(client, "grace@sentinel.demo")
    ms = client.get(f"/api/projects/{project['id']}", headers=hf).json()["milestones"][0]["id"]
    meta = '{"kind":"field_inspection","milestone_id":"%s","observed_pct":100,"client_submission_id":"offline-xyz"}' % ms
    a = client.post(f"/api/projects/{project['id']}/evidence", headers=hf, data={"meta": meta}).json()
    b = client.post(f"/api/projects/{project['id']}/evidence", headers=hf, data={"meta": meta}).json()
    assert a["id"] == b["id"] and b.get("duplicate_submission")


def test_resolution_requires_notes_and_is_audited(client, project):
    hp = h(client, "amaka@northbridge.demo")
    d = client.get(f"/api/projects/{project['id']}/discrepancies", headers=hp).json()[0]
    assert client.patch(f"/api/discrepancies/{d['id']}", headers=hp, json={"status": "resolved"}).status_code == 400
    r = client.patch(f"/api/discrepancies/{d['id']}", headers=hp, json={"status": "further_inspection", "resolution_notes": "Re-inspect"})
    assert r.status_code == 200
    audit = client.get(f"/api/projects/{project['id']}/audit", headers=hp).json()
    assert audit["chain"]["intact"]
    assert any(e["entity_id"] == d["id"] and e["action"] == "discrepancy.updated" for e in audit["events"])


def test_assistant_cites_records(client, project):
    r = client.post(f"/api/projects/{project['id']}/assistant", headers=h(client, "amaka@northbridge.demo"),
                    json={"question": "Which records contradict one another?"}).json()
    assert r["statements"]
    for s in r["statements"]:
        if s["type"] in ("verified_fact", "reported_claim"):
            assert s["record_refs"]


def test_report_and_csv(client, project):
    hp = h(client, "amaka@northbridge.demo")
    pdf = client.get(f"/api/projects/{project['id']}/report.pdf", headers=hp)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    csv = client.get(f"/api/projects/{project['id']}/export/discrepancies.csv", headers=hp)
    assert csv.status_code == 200 and "severity" in csv.text


def test_project_isolation(client, project):
    r = client.post("/api/auth/register", json={"org_name": "Unrelated Org", "org_type": "funder", "name": "X Y",
                                                "email": "x@unrelated.demo", "password": "password123"}).json()
    hx = {"Authorization": f"Bearer {r['token']}"}
    assert client.get(f"/api/projects/{project['id']}", headers=hx).status_code == 404
    assert client.get("/api/projects", headers=hx).json() == []


def test_release_gate(client, project):
    pm = h(client, "amaka@northbridge.demo")
    g = client.get(f"/api/projects/{project['id']}", headers=pm).json()["state"]["release_gate"]
    # ₦70m disbursed vs verified work on milestones 1-2 (₦28.5m) -> paid ahead of verified
    assert g["paid_ahead_of_verified"] > 40_000_000
    statuses = {r["seq"]: r["status"] for r in g["milestones"]}
    assert statuses[3] == "hold" and statuses[4] == "hold"
    assert all(r["recommended_release"] == 0 for r in g["milestones"] if r["status"] == "hold")
    # a payment above the evidence-backed amount is refused without an override, and audited with one
    m3 = next(r for r in g["milestones"] if r["seq"] == 5)
    body = {"record_type": "payment", "amount": 1_000_000, "milestone_id": m3["milestone_id"], "reference": "PV-TEST"}
    r = client.post(f"/api/projects/{project['id']}/financial-records", headers=pm, json=body)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "payment_gate"
    r = client.post(f"/api/projects/{project['id']}/financial-records", headers=pm, json=body | {"override_reason": "Board-approved advance"})
    assert r.status_code == 200
    audit = client.get(f"/api/projects/{project['id']}/audit", headers=pm).json()
    events = audit["events"] if isinstance(audit, dict) else audit
    assert any(e["action"] == "payment.gate_override" for e in events)


def test_report_is_verifiable(client, project):
    import hashlib
    pm = h(client, "amaka@northbridge.demo")
    pdf = client.get(f"/api/projects/{project['id']}/report.pdf", headers=pm | {"Origin": "https://example.test"}).content
    sha = hashlib.sha256(pdf).hexdigest()
    r = client.post("/api/public/reports/check", json={"sha256": sha}).json()
    assert r["match"] and r["report"]["audit_chain_intact"] and r["report"]["audit_head_still_in_chain"]
    rid = r["report"]["id"]
    assert client.get(f"/api/public/reports/{rid}").json()["pdf_sha256"] == sha
    tampered = hashlib.sha256(pdf + b" ").hexdigest()
    assert client.post("/api/public/reports/check", json={"sha256": tampered}).json()["match"] is False


def test_timeline_forecast(client, project):
    tl = client.get(f"/api/projects/{project['id']}/timeline", headers=h(client, "amaka@northbridge.demo")).json()
    assert tl["points"][-1]["reported"] == 80.0 and tl["forecast"]["days_late"] > 0


def test_observation_confidence_decays(project):
    f = project["measures"]["observation_freshness"]
    assert f["milestones"] and 0 < f["mean_confidence_pct"] <= 100 and f["half_life_days"] == 30


def test_stale_inspection_holds_release_and_raises_r9(client, project):
    pm = h(client, "amaka@northbridge.demo")
    road = next(p for p in client.get("/api/projects", headers=pm).json() if "Feeder Road" in p["name"])
    assert client.put("/api/rules", headers=pm, json={"stale_observation_days": 1}).status_code == 200
    try:
        client.post(f"/api/projects/{road['id']}/discrepancies/scan", headers=pm)
        st = client.get(f"/api/projects/{road['id']}", headers=pm).json()["state"]
        culverts = next(r for r in st["release_gate"]["milestones"] if r["seq"] == 2)
        assert culverts["status"] == "hold" and any(b["text"].startswith("Latest inspection") for b in culverts["blockers"])
        ds = client.get(f"/api/projects/{road['id']}/discrepancies", headers=pm).json()
        assert any(d["detection_method"] == "rule:R9-stale-observation" and d["status"] == "open" for d in ds)
    finally:
        client.put("/api/rules", headers=pm, json={"stale_observation_days": 60})
        client.post(f"/api/projects/{road['id']}/discrepancies/scan", headers=pm)
    ds = client.get(f"/api/projects/{road['id']}/discrepancies", headers=pm).json()
    assert not any(d["detection_method"] == "rule:R9-stale-observation" and d["status"] == "open" for d in ds)


def test_public_page_and_community_reports(client, project):
    pub = client.get(f"/api/public/projects/{project['ref']}").json()
    assert pub["progress"]["reported_pct"] == 80.0 and pub["community_reports"]["received"] >= 3
    assert "reporter_contact" not in str(pub) and "Hauwa" not in str(pub)
    assert client.get("/api/public/projects/FP-0000-9999").status_code == 404
    # name/contact without consent is refused; anonymous is fine
    assert client.post(f"/api/public/projects/{project['ref']}/reports", data={"message": "Saw nothing", "name": "A"}).status_code == 400
    rid = client.post(f"/api/public/projects/{project['ref']}/reports",
                      data={"message": "The site has been quiet all week.", "category": "no_work"}).json()["id"]
    # the delivery team cannot triage reports about its own project; dismissing needs a reason
    assert client.post(f"/api/community-reports/{rid}/triage", headers=h(client, "ibrahim@sahelbuild.demo"),
                       json={"action": "dismiss", "notes": "x"}).status_code == 403
    ver = h(client, "daniel@clearview.demo")
    assert client.post(f"/api/community-reports/{rid}/triage", headers=ver, json={"action": "dismiss"}).status_code == 400
    ms = client.get(f"/api/projects/{project['id']}", headers=ver).json()["milestones"][3]["id"]
    r = client.post(f"/api/community-reports/{rid}/triage", headers=ver, json={"action": "accept", "milestone_id": ms}).json()
    ev = client.get(f"/api/evidence/{r['evidence_id']}", headers=ver).json()
    assert ev["kind"] == "beneficiary_feedback" and rid in ev["description"]
    audit = client.get(f"/api/projects/{project['id']}/audit", headers=ver).json()
    assert audit["chain"]["intact"] and any(e["action"] == "community_report.received" for e in audit["events"])


def test_site_sign_pdf(client, project):
    r = client.get(f"/api/projects/{project['id']}/site-sign.pdf", headers=h(client, "grace@sentinel.demo"))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_contractor_track_record(client):
    rows = {r["name"]: r for r in client.get("/api/contractors", headers=h(client, "amaka@northbridge.demo")).json()["contractors"]}
    assert rows["Gombe Civil Works Ltd"]["band"] == "strong"
    assert rows["Sahel BuildWorks Ltd"]["confirmed_pct"] < rows["Tri-Star Construction Ltd"]["confirmed_pct"] < 100


def test_impact_model_and_demo_reset_guard(client):
    r = client.get("/api/public/impact").json()
    m = {x["key"]: x for x in r["metrics"]}
    assert m["exposure_avg"]["fp"]["mean"] < m["exposure_avg"]["base"]["mean"]
    assert r["tradeoffs"][0]["value"]["mean"] > 0  # honest contractors wait longer: reported, not hidden
    assert client.post("/api/demo/reset", headers=h(client, "amaka@northbridge.demo")).status_code == 403
