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
