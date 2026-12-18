"""Reconciliation, assurance measures and the rule-based discrepancy engine (PRD §6 FR-04/FR-08, §10).

Design rules from the PRD that this module enforces:
- Reported, independently observed and human-verified progress are kept apart.
- Disbursement % is never assumed to equal physical %: comparisons use the
  milestone payment schedule, and thresholds are configurable.
- Completeness, consistency and verification confidence are separate measures.
  There is no single "fraud score".
- Severity comes from documented rules, never from AI confidence.
"""
import math
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (Discrepancy, Evidence, EvidenceFile, FinancialRecord, Handover, Milestone, Project, RuleSetting,
                     UtilisationCheck, VerificationDecision)
from .security import Actor, audit
from .storage import hamming

DEFAULT_RULES = {
    "location_threshold_m": 1000.0,      # evidence further than this from the approved site is flagged
    "location_high_m": 5000.0,           # ... and treated as high severity beyond this
    "progress_gap_pct": 15.0,            # reported minus observed completion that triggers a flag
    "progress_gap_high_pct": 40.0,
    "payment_ahead_pct": 20.0,           # paid share of a milestone's scheduled payment above evidenced completion
    "duplicate_hamming": 6.0,            # perceptual-hash distance treated as "highly similar"
    "utilisation_followup_days": 90.0,   # after handover, a utilisation check is expected within this window
    "observation_half_life_days": 30.0,  # confidence in an inspection halves every N days: sites change
    "stale_observation_days": 60.0,      # older than this, an inspection no longer supports releasing unverified claims
}

RULE_DESCRIPTIONS = {
    "R1-location": "Evidence GPS differs from the approved site by more than location_threshold_m.",
    "R2-duplicate": "The same or a highly similar image (perceptual-hash distance <= duplicate_hamming) appears in another submission.",
    "R3-progress": "Reported completion exceeds independently observed completion by more than progress_gap_pct.",
    "R4-unlinked-payment": "A payment has no corresponding milestone in the payment schedule.",
    "R5-payment-ahead": "Paid share of a milestone's scheduled payment exceeds evidenced completion by more than payment_ahead_pct.",
    "R6-missing-evidence": "A milestone with reported progress lacks one or more required evidence items.",
    "R7-handover": "Project reported complete or handed over without a handover certificate.",
    "R8-utilisation": "Handed-over project has no utilisation check within utilisation_followup_days.",
    "R9-stale-observation": "The latest independent inspection of a milestone with unverified claims is older than stale_observation_days.",
    "AI-evidence": "AI evidence comparison judged a submission not to support its claim (signal only; severity capped at medium).",
}


def rules_for(db: Session, org_id: str) -> dict:
    vals = dict(DEFAULT_RULES)
    for r in db.scalars(select(RuleSetting).where(RuleSetting.org_id == org_id)):
        vals[r.key] = r.value
    return vals


def haversine_m(lat1, lng1, lat2, lng2) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# ---------------------------------------------------------------- state snapshot

def _weighted(ms: list[Milestone], pct: dict[str, float | None]) -> float:
    total = sum(m.weight_pct for m in ms) or 1
    return round(sum(m.weight_pct * (pct.get(m.id) or 0) for m in ms) / total, 1)


def _age_days(ts) -> int | None:
    if ts is None:
        return None
    return max(0, (date.today() - (ts.date() if hasattr(ts, "date") else ts)).days)


def project_state(db: Session, p: Project) -> dict:
    cfg = rules_for(db, p.owner_org_id)
    half_life, stale_after = cfg["observation_half_life_days"], cfg["stale_observation_days"]
    ms = list(p.milestones)
    evidence = list(db.scalars(select(Evidence).where(Evidence.project_id == p.id).order_by(Evidence.submitted_at)))
    decisions = list(db.scalars(
        select(VerificationDecision).join(Evidence, Evidence.id == VerificationDecision.evidence_id)
        .where(Evidence.project_id == p.id).order_by(VerificationDecision.created_at)))
    fin = list(db.scalars(select(FinancialRecord).where(FinancialRecord.project_id == p.id).order_by(FinancialRecord.record_date)))

    latest_decision: dict[str, VerificationDecision] = {}
    for d in decisions:
        latest_decision[d.evidence_id] = d

    observed: dict[str, float | None] = {}
    observed_src: dict[str, str] = {}
    observed_at: dict[str, object] = {}
    verified: dict[str, float | None] = {}
    verified_src: dict[str, str] = {}
    satisfied: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for ev in evidence:
        if ev.status == "rejected" or not ev.milestone_id:
            continue
        for item in ev.satisfies or []:
            satisfied[ev.milestone_id][item].append(ev.id)
        if ev.kind == "field_inspection" and ev.observed_pct is not None:
            observed[ev.milestone_id] = ev.observed_pct
            observed_src[ev.milestone_id] = ev.id
            observed_at[ev.milestone_id] = ev.captured_at or ev.submitted_at
        d = latest_decision.get(ev.id)
        if d and d.decision == "verified":
            pct = d.verified_pct if d.verified_pct is not None else (
                ev.observed_pct if ev.kind == "field_inspection" else ev.claimed_pct)
            if pct is not None:
                verified[ev.milestone_id] = pct
                verified_src[ev.milestone_id] = d.id

    paid_by_ms: dict[str, float] = defaultdict(float)
    paid_refs: dict[str, list[str]] = defaultdict(list)
    unlinked_payments = []
    for f in fin:
        if f.record_type in ("payment", "disbursement"):
            if f.milestone_id:
                paid_by_ms[f.milestone_id] += f.amount
                paid_refs[f.milestone_id].append(f.id)
            else:
                unlinked_payments.append(f)

    milestones_out = []
    total_required = total_satisfied = 0
    for m in ms:
        req = list(m.required_evidence or [])
        sat = {item: satisfied[m.id].get(item, []) for item in req}
        outstanding = [i for i, refs in sat.items() if not refs]
        if m.reported_pct > 0:
            total_required += len(req)
            total_satisfied += len(req) - len(outstanding)
        age = _age_days(observed_at.get(m.id))
        milestones_out.append({
            "id": m.id, "seq": m.seq, "name": m.name, "weight_pct": m.weight_pct,
            "payment_amount": m.payment_amount, "paid_amount": paid_by_ms.get(m.id, 0.0), "payment_refs": paid_refs.get(m.id, []),
            "reported_pct": m.reported_pct,
            "observed_pct": observed.get(m.id), "observed_ref": observed_src.get(m.id),
            "observed_at": observed_at[m.id].isoformat() if m.id in observed_at else None,
            "observed_age_days": age,
            "observed_confidence_pct": round(100 * 0.5 ** (age / half_life), 0) if age is not None and half_life > 0 else None,
            "observed_stale": age is not None and age > stale_after,
            "verified_pct": verified.get(m.id), "verified_ref": verified_src.get(m.id),
            "required_evidence": req, "evidence_by_item": sat, "outstanding_evidence": outstanding,
            "due_date": m.due_date.isoformat() if m.due_date else None,
        })

    s = lambda t: sum(f.amount for f in fin if f.record_type == t)
    disbursed = s("payment") + s("disbursement")
    variations = s("variation_order")
    adjusted_contract = (p.contract_value or 0) + variations
    reported = _weighted(ms, {m.id: m.reported_pct for m in ms})
    obs_overall = _weighted(ms, observed)
    ver_overall = _weighted(ms, verified)
    earned = lambda pct: round(sum(m.payment_amount * (pct.get(m.id) or 0) / 100 for m in ms), 2)

    open_disc = list(db.scalars(select(Discrepancy).where(
        Discrepancy.project_id == p.id, Discrepancy.status.in_(("open", "under_investigation", "further_inspection")))))
    sev_counts = {k: 0 for k in ("low", "medium", "high", "critical")}
    for d in open_disc:
        sev_counts[d.severity] = sev_counts.get(d.severity, 0) + 1

    gate = release_gate(milestones_out, open_disc, disbursed, earned(verified), earned(observed), unlinked_payments)
    # freshness matters where inspections still stand in for verification: claims above verified progress
    live = [m for m in milestones_out if m["observed_age_days"] is not None and m["reported_pct"] > (m["verified_pct"] or 0)]

    stale_n = sum(1 for m in live if m["observed_stale"])
    inspected = any(m["observed_at"] for m in milestones_out)
    return {
        "verdict": verdict_of(gate, sev_counts, stale_n, adjusted_contract, inspected, disbursed),
        "progress": {
            "reported_pct": reported,
            "observed_pct": obs_overall,
            "verified_pct": ver_overall,
            "note": "Reported = latest contractor/implementer claims. Observed = latest independent field inspection "
                    "(may be awaiting review). Verified = human-verified evidence only.",
        },
        "finance": {
            "currency": p.currency,
            "approved_budget": p.approved_budget,
            "contract_value": p.contract_value,
            "budget_minus_contract": round((p.approved_budget or 0) - (p.contract_value or 0), 2),
            "approved_variations": variations,
            "adjusted_contract_value": adjusted_contract,
            "disbursed": disbursed,
            "invoiced": s("invoice"),
            "disbursed_pct_of_contract": round(100 * disbursed / adjusted_contract, 1) if adjusted_contract else None,
            "schedule_value_reported": earned({m.id: m.reported_pct for m in ms}),
            "schedule_value_observed": earned(observed),
            "schedule_value_verified": earned(verified),
            "paid_minus_verified_value": round(disbursed - earned(verified), 2),
            "unlinked_payments": [{"id": f.id, "amount": f.amount, "reference": f.reference} for f in unlinked_payments],
            "note": "Schedule value = sum of each milestone's scheduled payment x its completion. Disbursement % is not "
                    "assumed to equal physical %; compare against the payment schedule.",
        },
        "measures": {
            "evidence_completeness": {
                "satisfied": total_satisfied, "required": total_required,
                "pct": round(100 * total_satisfied / total_required, 1) if total_required else None,
                "explanation": "Required evidence items submitted, across milestones that have reported progress.",
            },
            "evidence_consistency": {
                "open_discrepancies": len(open_disc), "by_severity": sev_counts,
                "explanation": "Whether available records agree. Counts unresolved discrepancies; not a fraud indicator.",
            },
            "observation_freshness": {
                "milestones": len(live),
                "oldest_age_days": max((m["observed_age_days"] for m in live), default=None),
                "mean_confidence_pct": round(sum(m["observed_confidence_pct"] for m in live) / len(live), 0) if live else None,
                "stale_milestones": sum(1 for m in live if m["observed_stale"]),
                "half_life_days": half_life, "stale_after_days": stale_after,
                "explanation": f"Sites change after an inspection. Confidence in an inspection halves every {half_life:.0f} days; "
                               f"after {stale_after:.0f} days it no longer supports releasing unverified claims. "
                               "Counted on milestones whose claims are not yet fully verified.",
            },
            "verification_confidence": {
                "pct_of_reported_verified": round(min(100.0, 100 * ver_overall / reported), 1) if reported else None,
                "explanation": "Share of reported progress supported by human-verified independent evidence.",
            },
        },
        "milestones": milestones_out,
        "release_gate": gate,
        "outstanding_evidence": [
            {"milestone_id": m["id"], "milestone": m["name"], "item": i} for m in milestones_out for i in m["outstanding_evidence"]],
    }


# ---------------------------------------------------------------- the verdict

def verdict_of(gate: dict, sev: dict, stale: int, contract: float, inspected: bool, disbursed: float) -> dict:
    """One plain-language call on paying, for people who will not read the detail. Recommendations, not findings."""
    cur_ahead = gate["paid_ahead_of_verified"]
    holds = sum(1 for r in gate["milestones"] if r["status"] == "hold")
    serious = (sev.get("critical") or 0) + (sev.get("high") or 0)
    material = cur_ahead > max(1.0, 0.02 * (contract or 0))
    if not inspected and not disbursed and not holds:
        tone, label = "check", "Awaiting first inspection"
    elif material and (holds or serious):
        tone, label = "stop", "Hold further payment"
    elif holds or serious or stale or material:
        tone, label = "check", "Check before paying"
    elif gate["recommended_release"] > 0:
        tone, label = "go", "Ready to release"
    else:
        tone, label = "go", "Evidence supports payments"
    return {"tone": tone, "label": label, "paid_ahead_of_verified": cur_ahead, "holds": holds, "serious": serious,
            "stale": stale, "recommended_release": gate["recommended_release"]}


# ---------------------------------------------------------------- payment release gate

def release_gate(milestones: list[dict], open_disc: list, disbursed: float, verified_value: float,
                 observed_value: float, unlinked: list) -> dict:
    """Evidence-backed payment recommendation per milestone.

    Only human-verified work supports a release. Independent observation alone is
    "pending verification"; contractor claims alone support nothing. Blocking
    discrepancies (high/critical, open) and missing required evidence put a hold on it.
    This is a recommendation for a human approver, never an automatic payment decision.
    """
    rows, total_release, total_held = [], 0.0, 0.0
    for m in milestones:
        pay = m["payment_amount"] or 0
        paid = m["paid_amount"] or 0
        claim_v = pay * (m["reported_pct"] or 0) / 100
        ver_v = pay * (m["verified_pct"] or 0) / 100
        obs_v = pay * (m["observed_pct"] or 0) / 100
        outstanding_claim = max(0.0, claim_v - paid)
        supportable = max(0.0, min(claim_v, ver_v) - paid)
        paid_ahead = max(0.0, paid - ver_v)
        blockers = []
        for d in open_disc:
            if d.milestone_id == m["id"] and d.severity in ("high", "critical"):
                blockers.append({"text": f"{d.severity.title()} discrepancy open: {d.title}", "ref": d.id})
        if m["reported_pct"] > 0:
            for item in m["outstanding_evidence"]:
                blockers.append({"text": f"Required evidence missing: {item}", "ref": m["id"]})
        if outstanding_claim > 0 and m["observed_pct"] is None:
            blockers.append({"text": "No independent field inspection yet", "ref": m["id"]})
        elif outstanding_claim > 0 and (m["verified_pct"] or 0) < (m["observed_pct"] or 0):
            blockers.append({"text": f"Observed {m['observed_pct']:.0f}% awaits a human verification decision",
                             "ref": m["observed_ref"] or m["id"]})
        if m.get("observed_stale") and supportable < outstanding_claim - 0.5:
            blockers.append({"text": f"Latest inspection is {m['observed_age_days']} days old (confidence {m['observed_confidence_pct']:.0f}%); "
                                     "request a fresh inspection", "ref": m["observed_ref"] or m["id"]})

        if pay <= 0:
            status, reason = "not_scheduled", "No scheduled payment for this milestone."
        elif paid_ahead > 0.5:
            status = "hold"
            reason = f"Already paid {paid_ahead:,.0f} beyond the value of verified work; no further release until verified progress catches up."
        elif outstanding_claim <= 0.5:
            status = "settled" if paid > 0 else "not_due"
            reason = "Payments match the claimed work." if paid > 0 else "No progress claimed yet."
        elif any(b["text"].startswith(("High", "Critical", "Required")) for b in blockers):
            status, reason = "hold", "Blocking discrepancies or missing required evidence."
        elif any(b["text"].startswith("Latest inspection") for b in blockers):
            status, reason = "hold", "The latest independent inspection is too old to rely on; inspect again before releasing."
        elif supportable >= outstanding_claim - 0.5:
            status, reason = "release", "Claimed work is human-verified."
        elif supportable > 0:
            status, reason = "partial", "Only part of the claimed work is human-verified."
        else:
            status, reason = "hold", "Claimed work is not yet human-verified."
        recommend = round(supportable, 2) if status in ("release", "partial") else 0.0
        held = round(max(0.0, outstanding_claim - recommend), 2)
        total_release += recommend
        total_held += held
        rows.append({
            "milestone_id": m["id"], "seq": m["seq"], "name": m["name"], "status": status, "reason": reason,
            "scheduled": pay, "paid": paid, "claimed_value": round(claim_v, 2), "observed_value": round(obs_v, 2),
            "verified_value": round(ver_v, 2), "outstanding_claim": round(outstanding_claim, 2),
            "recommended_release": recommend, "held": held, "paid_ahead_of_verified": round(paid_ahead, 2),
            "blockers": blockers,
        })
    unlinked_total = sum(f.amount for f in unlinked)
    return {
        "milestones": rows,
        "recommended_release": round(total_release, 2),
        "held_claims": round(total_held, 2),
        "paid_ahead_of_verified": round(max(0.0, disbursed - verified_value), 2),
        "paid_ahead_of_observed": round(max(0.0, disbursed - observed_value), 2),
        "unlinked_paid": round(unlinked_total, 2),
        "note": "Recommendation for a human approver. Only human-verified work supports a release; independent "
                "observation is pending verification; contractor claims alone support nothing.",
    }


def payment_cap(st: dict, milestone_id: str | None) -> float | None:
    """Most a new payment against this milestone can be without an override (None = no cap applies)."""
    if not milestone_id:
        return 0.0  # payments must be linked to a milestone to be evidence-backed
    for r in st["release_gate"]["milestones"]:
        if r["milestone_id"] == milestone_id:
            return r["recommended_release"]
    return None


# ---------------------------------------------------------------- rule engine

def _sev_rule(gap: float, high: float) -> str:
    return "high" if gap >= high else ("medium" if gap >= (high / 1.6) else "low")


def run_rules(db: Session, p: Project, actor: Actor | None = None) -> list[Discrepancy]:
    cfg = rules_for(db, p.owner_org_id)
    st = project_state(db, p)
    found: list[dict] = []

    def add(**kw):
        found.append(kw)

    evidence = list(db.scalars(select(Evidence).where(Evidence.project_id == p.id)))
    ms_by_id = {m.id: m for m in p.milestones}

    # R1 location
    for ev in evidence:
        if ev.status == "rejected" or ev.distance_from_site_m is None:
            continue
        if ev.distance_from_site_m > cfg["location_threshold_m"]:
            km = ev.distance_from_site_m / 1000
            sev = "high" if ev.distance_from_site_m > cfg["location_high_m"] else "medium"
            add(rule_key=f"R1:{ev.id}", category="location_mismatch", milestone_id=ev.milestone_id,
                title=f"Evidence {ev.id} recorded {km:.1f} km from the approved site",
                description=(f"Submission {ev.id} ({ev.kind.replace('_', ' ')}) carries coordinates "
                             f"({ev.lat:.5f}, {ev.lng:.5f}), {km:.2f} km from the approved project location "
                             f"({p.lat:.5f}, {p.lng:.5f}). GPS is a signal, not proof: the evidence may still be "
                             "genuine (e.g. captured at a supplier yard) and needs corroboration."),
                evidence_refs=[ev.id, p.id], detection_method="rule:R1-location", severity=sev,
                severity_basis=f"distance {ev.distance_from_site_m:.0f} m vs threshold {cfg['location_threshold_m']:.0f} m "
                               f"(high above {cfg['location_high_m']:.0f} m)")

    # R2 duplicates — compare this project's images against all stored evidence images
    files = list(db.scalars(select(EvidenceFile).where(EvidenceFile.phash.is_not(None))))
    ev_project = {e.id: e for e in db.scalars(select(Evidence))}
    mine = [f for f in files if ev_project.get(f.evidence_id) and ev_project[f.evidence_id].project_id == p.id]
    for f in mine:
        for g in files:
            if g.id == f.id or g.evidence_id == f.evidence_id:
                continue
            dist = hamming(f.phash, g.phash)
            if dist <= cfg["duplicate_hamming"]:
                a, b = sorted([f.evidence_id, g.evidence_id])
                other = ev_project[g.evidence_id]
                cross = other.project_id != p.id
                add(rule_key=f"R2:{a}:{b}", category="potential_duplicate_evidence",
                    milestone_id=ev_project[f.evidence_id].milestone_id,
                    title=f"Image in {f.evidence_id} is {'identical' if dist == 0 else 'highly similar'} to one in {g.evidence_id}"
                          + (" (different project)" if cross else ""),
                    description=(f"File {f.document_id} in {f.evidence_id} and file {g.document_id} in {g.evidence_id} "
                                 f"have perceptual-hash distance {dist}. "
                                 + ("The other submission belongs to a different project. " if cross else "")
                                 + "Similarity does not establish fraud; a reviewer should confirm whether the same "
                                   "photograph was reused to support a different claim."),
                    evidence_refs=[f.evidence_id, g.evidence_id, f.document_id, g.document_id],
                    detection_method="rule:R2-duplicate", severity="high" if cross else "medium",
                    severity_basis=f"hash distance {dist} <= {cfg['duplicate_hamming']:.0f}; "
                                   + ("cross-project reuse => high" if cross else "same project => medium"))

    # R3 progress (milestone + project level)
    for m in st["milestones"]:
        if m["observed_pct"] is None:
            continue
        gap = m["reported_pct"] - m["observed_pct"]
        if gap > cfg["progress_gap_pct"]:
            sev = _sev_rule(gap, cfg["progress_gap_high_pct"])
            if m["paid_amount"] > 0 and sev != "high":
                sev = "high"
            add(rule_key=f"R3:{m['id']}", category="progress_mismatch", milestone_id=m["id"],
                title=f"Milestone '{m['name']}': reported {m['reported_pct']:.0f}% vs observed {m['observed_pct']:.0f}%",
                description=(f"The latest claim records {m['reported_pct']:.0f}% completion for '{m['name']}', but the "
                             f"independent field inspection {m['observed_ref']} observed {m['observed_pct']:.0f}% "
                             f"(gap {gap:.0f} points)."
                             + (f" Payments of {m['paid_amount']:,.0f} are already recorded against this milestone." if m["paid_amount"] else "")),
                evidence_refs=[m["id"], m["observed_ref"], *m["payment_refs"]], detection_method="rule:R3-progress",
                severity=sev, severity_basis=f"gap {gap:.0f} pts (threshold {cfg['progress_gap_pct']:.0f}, high at "
                                             f"{cfg['progress_gap_high_pct']:.0f}); payment recorded => high")
    pr = st["progress"]
    if any(m["observed_pct"] is not None for m in st["milestones"]):
        gap = pr["reported_pct"] - pr["observed_pct"]
        if gap > cfg["progress_gap_pct"]:
            dpct = st["finance"]["disbursed_pct_of_contract"] or 0
            sev = _sev_rule(gap, cfg["progress_gap_high_pct"])
            if sev == "high" and dpct - pr["observed_pct"] > cfg["payment_ahead_pct"]:
                sev = "critical"
            add(rule_key="R3:project", category="progress_mismatch", milestone_id=None,
                title=f"Project reported {pr['reported_pct']:.0f}% complete; independent observation {pr['observed_pct']:.0f}%",
                description=(f"Weighted across all milestones, reported completion is {pr['reported_pct']:.1f}% but independent "
                             f"field inspections support {pr['observed_pct']:.1f}% (human-verified: {pr['verified_pct']:.1f}%). "
                             f"Recorded disbursement is {dpct:.1f}% of the adjusted contract value."),
                evidence_refs=[p.id] + [m["observed_ref"] for m in st["milestones"] if m["observed_ref"]],
                detection_method="rule:R3-progress", severity=sev,
                severity_basis=f"gap {gap:.0f} pts; critical when also disbursed% exceeds observed% by > {cfg['payment_ahead_pct']:.0f} pts")

    # R4 unlinked payments
    for f in st["finance"]["unlinked_payments"]:
        add(rule_key=f"R4:{f['id']}", category="financial_inconsistency", milestone_id=None,
            title=f"Payment {f['id']} ({f['amount']:,.0f}) has no corresponding milestone",
            description=(f"Payment {f['id']} (ref '{f['reference']}') is not associated with any milestone in the payment "
                         "schedule. Financial review requested to establish what deliverable it relates to."),
            evidence_refs=[f["id"]], detection_method="rule:R4-unlinked-payment", severity="medium",
            severity_basis="unlinked payment => medium (financial review)")

    # R5 payment ahead of evidenced progress
    for m in st["milestones"]:
        if not m["payment_amount"] or not m["paid_amount"]:
            continue
        paid_pct = 100 * m["paid_amount"] / m["payment_amount"]
        evidenced = m["verified_pct"] if m["verified_pct"] is not None else (m["observed_pct"] or 0)
        if paid_pct - evidenced > cfg["payment_ahead_pct"]:
            add(rule_key=f"R5:{m['id']}", category="financial_inconsistency", milestone_id=m["id"],
                title=f"'{m['name']}': {paid_pct:.0f}% of scheduled payment released, {evidenced:.0f}% evidenced",
                description=(f"{m['paid_amount']:,.0f} of the {m['payment_amount']:,.0f} scheduled for '{m['name']}' has been "
                             f"paid ({', '.join(m['payment_refs'])}), but independent evidence supports {evidenced:.0f}% "
                             "completion. This may reflect an advance agreed in the contract; confirm against contract terms."),
                evidence_refs=[m["id"], *m["payment_refs"]] + ([m["observed_ref"]] if m["observed_ref"] else []),
                detection_method="rule:R5-payment-ahead", severity="high" if paid_pct - evidenced >= 50 else "medium",
                severity_basis=f"paid {paid_pct:.0f}% vs evidenced {evidenced:.0f}% (threshold {cfg['payment_ahead_pct']:.0f}; high at 50)")

    # R6 missing evidence
    for m in st["milestones"]:
        if m["reported_pct"] > 0 and m["outstanding_evidence"]:
            add(rule_key=f"R6:{m['id']}", category="missing_milestone_evidence", milestone_id=m["id"],
                title=f"'{m['name']}' reported {m['reported_pct']:.0f}% but required evidence is missing",
                description=(f"Outstanding: {'; '.join(m['outstanding_evidence'])}. The completion claim cannot be "
                             "independently supported until these are provided. Missing evidence is not itself an "
                             "indication of misconduct."),
                evidence_refs=[m["id"]], detection_method="rule:R6-missing-evidence",
                severity="high" if m["paid_amount"] > 0 else "medium",
                severity_basis="payment already released => high, otherwise medium")

    # R9 stale observation
    for m in st["milestones"]:
        if m["observed_stale"] and m["reported_pct"] > (m["verified_pct"] or 0):
            add(rule_key=f"R9:{m['id']}", category="missing_milestone_evidence", milestone_id=m["id"],
                title=f"'{m['name']}': latest inspection is {m['observed_age_days']} days old",
                description=(f"The latest independent inspection ({m['observed_ref']}, {m['observed_at'][:10]}) is "
                             f"{m['observed_age_days']} days old, beyond the {cfg['stale_observation_days']:.0f}-day limit, while "
                             f"{m['reported_pct']:.0f}% is claimed and {(m['verified_pct'] or 0):.0f}% is verified. Its confidence "
                             f"has decayed to {m['observed_confidence_pct']:.0f}%. A fresh inspection is needed before more is released."),
                evidence_refs=[m["id"]] + ([m["observed_ref"]] if m["observed_ref"] else []),
                detection_method="rule:R9-stale-observation", severity="medium",
                severity_basis=f"inspection age {m['observed_age_days']} d > {cfg['stale_observation_days']:.0f} d with unverified claims => medium")

    # R7 handover
    handovers = list(db.scalars(select(Handover).where(Handover.project_id == p.id)))
    has_cert = any(h.document_id for h in handovers)
    if (p.handover_status not in ("not_completed",) or pr["reported_pct"] >= 100) and not has_cert:
        add(rule_key="R7:project", category="incomplete_handover", milestone_id=None,
            title="Handover certificate missing",
            description=(f"Handover status is '{p.handover_status.replace('_', ' ')}' / reported completion "
                         f"{pr['reported_pct']:.0f}%, but no handover certificate has been uploaded."),
            evidence_refs=[p.id] + [h.id for h in handovers], detection_method="rule:R7-handover", severity="high",
            severity_basis="completion/handover asserted without certificate => high")

    # R8 utilisation
    if p.handover_status in ("handed_over", "operational", "partially_operational", "non_operational"):
        checks = list(db.scalars(select(UtilisationCheck).where(UtilisationCheck.project_id == p.id)))
        ho_date = max((h.handover_date for h in handovers if h.handover_date), default=None)
        due = ho_date + timedelta(days=int(cfg["utilisation_followup_days"])) if ho_date else None
        if not checks and (due is None or date.today() >= due):
            add(rule_key="R8:project", category="unconfirmed_utilisation", milestone_id=None,
                title="No post-completion utilisation evidence",
                description="The project is recorded as handed over but no follow-up utilisation check exists. "
                            "Completion is not the same as service delivery; post-completion verification requested.",
                evidence_refs=[p.id] + [h.id for h in handovers], detection_method="rule:R8-utilisation",
                severity="medium", severity_basis="handover without follow-up => medium")
        elif any(c.operational_status == "non_operational" for c in checks):
            c = next(c for c in checks if c.operational_status == "non_operational")
            add(rule_key=f"R8:{c.id}", category="unconfirmed_utilisation", milestone_id=None,
                title="Facility reported non-operational after handover",
                description=f"Utilisation check {c.id} recorded the facility as non-operational: {c.observations}",
                evidence_refs=[c.id], detection_method="rule:R8-utilisation", severity="high",
                severity_basis="non-operational after handover => high")

    # AI evidence-comparison signals (stored on evidence by the async AI job)
    for ev in evidence:
        ai = ev.ai_observations or {}
        if ev.status != "rejected" and ai.get("assessment") == "does_not_support":
            add(rule_key=f"AI:{ev.id}", category="quality_concern", milestone_id=ev.milestone_id,
                title=f"AI review: media in {ev.id} may not support the claimed milestone",
                description=(f"AI-generated observation (unverified): {ai.get('summary', '')} "
                             "A human reviewer must examine the original media."),
                evidence_refs=[ev.id], detection_method="ai:evidence-comparison", severity="medium",
                severity_basis="AI-only signal => capped at medium pending human review")

    created = []
    found_keys = {kw["rule_key"] for kw in found}
    # Findings no human has touched yet track the current state: refresh them, or clear them once the condition is gone.
    for d in db.scalars(select(Discrepancy).where(Discrepancy.project_id == p.id, Discrepancy.rule_key.is_not(None),
                                                  Discrepancy.status == "open", Discrepancy.assigned_to.is_(None))):
        if d.rule_key not in found_keys:
            d.status = "resolved"
            d.resolution_notes = "Automatically cleared: the condition was no longer detected on re-scan."
            audit(db, actor, "discrepancy.auto_cleared", "discrepancy", d.id, p.id, {"rule_key": d.rule_key, "title": d.title})
    for kw in found:
        exists = db.scalar(select(Discrepancy).where(Discrepancy.project_id == p.id, Discrepancy.rule_key == kw["rule_key"]))
        if exists:
            if exists.status == "open" and exists.assigned_to is None and (
                    exists.title != kw["title"] or exists.severity != kw["severity"]):
                before = {"title": exists.title, "severity": exists.severity}
                for k in ("title", "description", "evidence_refs", "severity", "severity_basis", "milestone_id"):
                    setattr(exists, k, kw[k])
                audit(db, actor, "discrepancy.refreshed", "discrepancy", exists.id, p.id,
                      {"from": before, "to": {"title": exists.title, "severity": exists.severity}})
            elif exists.status == "resolved" and exists.resolution_notes.startswith("Automatically cleared"):
                exists.status = "open"  # condition re-appeared
                exists.resolution_notes = ""
                audit(db, actor, "discrepancy.reopened", "discrepancy", exists.id, p.id, {"rule_key": exists.rule_key})
            continue
        d = Discrepancy(project_id=p.id, **kw)
        db.add(d)
        db.flush()
        audit(db, actor, "discrepancy.detected", "discrepancy", d.id, p.id,
              {"category": d.category, "severity": d.severity, "method": d.detection_method, "title": d.title})
        created.append(d)
    return created


# ---------------------------------------------------------------- timeline and forecast

def project_timeline(db: Session, p: Project) -> dict:
    """Reported / observed / verified / paid over time, the planned curve from milestone due dates,
    and a completion forecast from the independently observed rate (never from claims)."""
    ms = list(p.milestones)
    ids = {m.id for m in ms}
    weight = {m.id: m.weight_pct for m in ms}
    total_w = sum(weight.values()) or 1
    contract = p.contract_value or 0
    day = lambda d: d.date() if hasattr(d, "date") else d

    events = []  # (date, order, kind, payload)
    for ev in db.scalars(select(Evidence).where(Evidence.project_id == p.id)):
        if ev.status == "rejected" or ev.milestone_id not in ids:
            continue
        when = day(ev.captured_at or ev.submitted_at)
        if ev.kind == "contractor_report" and ev.claimed_pct is not None:
            events.append((when, 0, "reported", ev.milestone_id, ev.claimed_pct, ev.id))
        elif ev.kind == "field_inspection" and ev.observed_pct is not None:
            events.append((when, 1, "observed", ev.milestone_id, ev.observed_pct, ev.id))
    for d, ev in db.execute(select(VerificationDecision, Evidence).join(Evidence, Evidence.id == VerificationDecision.evidence_id)
                            .where(Evidence.project_id == p.id)):
        if ev.milestone_id not in ids:
            continue
        pct = d.verified_pct if d.verified_pct is not None else (ev.observed_pct if ev.kind == "field_inspection" else ev.claimed_pct)
        events.append((day(d.created_at), 2, "verified", ev.milestone_id, pct if d.decision == "verified" else None, d.id))
    for f in db.scalars(select(FinancialRecord).where(FinancialRecord.project_id == p.id)):
        if f.record_type in ("payment", "disbursement") and f.record_date:
            events.append((f.record_date, 3, "paid", f.milestone_id, f.amount, f.id))
    events.sort(key=lambda e: (e[0], e[1]))

    cur = {"reported": {}, "observed": {}, "verified": {}}
    paid = 0.0
    pts: list[dict] = []
    overall = lambda k: round(sum(weight[m] * v for m, v in cur[k].items() if v is not None) / total_w, 1)
    start = p.planned_start or (events[0][0] if events else None)
    if start:
        pts.append({"date": start.isoformat(), "reported": 0, "observed": 0, "verified": 0, "paid": 0, "events": []})
    for when, _, kind, mid, val, ref in events:
        if kind == "paid":
            paid += val
        elif kind == "verified":
            if val is not None:
                cur["verified"][mid] = val
        else:
            cur[kind][mid] = val
        point = {"date": when.isoformat(), "reported": overall("reported"), "observed": overall("observed"),
                 "verified": overall("verified"), "paid": round(100 * paid / contract, 1) if contract else 0,
                 "events": [{"kind": kind, "ref": ref}]}
        if pts and pts[-1]["date"] == point["date"]:
            point["events"] = pts[-1]["events"] + point["events"]
            pts[-1] = point
        else:
            pts.append(point)

    planned, acc = [], 0.0
    if start:
        planned.append({"date": start.isoformat(), "pct": 0})
    for m in sorted((m for m in ms if m.due_date), key=lambda m: m.due_date):
        acc += 100 * m.weight_pct / total_w
        planned.append({"date": m.due_date.isoformat(), "pct": round(acc, 1)})

    forecast = None
    obs_pts = [e for e in events if e[2] == "observed"]
    if start and obs_pts and pts:
        last_obs_date = max(e[0] for e in obs_pts)
        obs_now = next((x["observed"] for x in reversed(pts) if x["date"] <= last_obs_date.isoformat()), 0)
        rep_now = pts[-1]["reported"]
        elapsed = max(1, (last_obs_date - start).days)
        if obs_now > 0:
            days_total = elapsed * 100 / obs_now
            proj = start + timedelta(days=round(days_total))
            late = (proj - p.expected_completion).days if p.expected_completion else None
            forecast = {
                "basis": f"Independently observed {obs_now:.0f}% after {elapsed} days (to {last_obs_date.isoformat()}); "
                         "assumes the same average rate continues. Contractor claims are not used.",
                "observed_pct": obs_now, "reported_pct": rep_now,
                "observed_rate_per_month": round(obs_now / elapsed * 30.4, 1),
                "projected_completion": proj.isoformat(),
                "expected_completion": p.expected_completion.isoformat() if p.expected_completion else None,
                "days_late": late,
            }
    return {"start": start.isoformat() if start else None,
            "expected_completion": p.expected_completion.isoformat() if p.expected_completion else None,
            "points": pts, "planned": planned, "forecast": forecast,
            "note": "Each line steps when a record arrives: reported = contractor claims (by capture date), observed = field "
                    "inspections, verified = human decisions, paid = recorded payments as % of contract."}
