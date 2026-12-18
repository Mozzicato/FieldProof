"""Impact model (SIMULATED): the same portfolio paid two ways.

Baseline: pay on the contractor's progress certificate (how most public works are paid).
FieldProof: pay only for human-verified work, from independent inspections every `inspect_every` months.

Both policies see the identical world - same contractors, stalls, abandonments and reports - so any difference is the
policy. Inspection noise uses its own random stream, so changing the cadence does not change the world. The parameters
are illustrative assumptions, not measurements; vary them with `run(overrides)` and `sensitivity()`.
"""
import random
from statistics import mean

CONFIG = {
    "projects": 40, "months": 18,
    "contract_min_m": 30, "contract_max_m": 200,          # contract value, NGN millions
    "planned_months_min": 8, "planned_months_max": 14,
    "share_optimistic": 0.25,   # report 10-20 points ahead of the work
    "share_bad": 0.12,          # report 30-50 points ahead and keep claiming while the site is idle
    "stall_prob_month": 0.03, "bad_stall_prob_month": 0.15, "stall_months_min": 2, "stall_months_max": 6,
    "abandon_share_of_bad_stalls": 0.5,
    "inspect_every": 2,         # months between independent inspections
    "inspection_noise_pts": 5.0,
    "verify_lag_months": 1,     # a reviewer confirms an inspection the month after it
    "inspection_cost_naira": 180_000,
    "worlds": 10,
}


def _project(cfg: dict, rnd: random.Random, obs_rnd: random.Random, acc: dict):
    T, k = cfg["months"], max(1, int(cfg["inspect_every"]))
    C = rnd.uniform(cfg["contract_min_m"], cfg["contract_max_m"]) * 1e6
    plan = rnd.randint(cfg["planned_months_min"], cfg["planned_months_max"])
    rate = 100 / plan
    u = rnd.random()
    kind = "bad" if u < cfg["share_bad"] else ("optimistic" if u < cfg["share_bad"] + cfg["share_optimistic"] else "honest")
    acc["kinds"][kind] += 1
    bias = {"honest": 0.0, "optimistic": rnd.uniform(10, 20), "bad": rnd.uniform(30, 50)}[kind]
    p_stall = cfg["bad_stall_prob_month"] if kind == "bad" else cfg["stall_prob_month"]
    true = rep = best_ver = 0.0
    pending: list[tuple[int, float]] = []
    stall_left, abandoned_at = 0, None
    paid_b = paid_f = 0.0
    for t in range(T):
        # the physical work
        if abandoned_at is None and true < 100:
            if stall_left == 0 and rnd.random() < p_stall:
                stall_left = rnd.randint(cfg["stall_months_min"], cfg["stall_months_max"])
                if kind == "bad" and rnd.random() < cfg["abandon_share_of_bad_stalls"]:
                    abandoned_at = t
            if stall_left > 0:
                stall_left -= 1
            elif abandoned_at is None:
                true = min(100.0, true + rate)
        # what is reported: over-reporters run ahead of the work and keep claiming on an idle site
        target = 100.0 if true >= 100 else min(100.0, true + bias)
        if bias and (stall_left > 0 or abandoned_at is not None):
            target = max(target, min(100.0, rep + rate * 0.5))
        rep = max(rep, target)
        paid_b = C * rep / 100                                   # baseline: pay on certificate
        if t % k == 0 and best_ver < 100:                         # FieldProof: inspect, verify next month, pay verified only
            acc["inspections"] += 1
            obs = 100.0 if true >= 100 else max(0.0, min(100.0, true + obs_rnd.gauss(0, cfg["inspection_noise_pts"])))
            pending.append((t + cfg["verify_lag_months"], obs))
            if abandoned_at is not None and t > abandoned_at and "fp_seen" not in acc["cur"]:
                acc["cur"]["fp_seen"] = t - abandoned_at
        for item in [x for x in pending if x[0] <= t]:
            best_ver = max(best_ver, item[1])
            pending.remove(item)
        paid_f = C * min(best_ver, rep) / 100
        acc["ahead_b"][t] += max(0.0, paid_b - C * true / 100)
        acc["ahead_f"][t] += max(0.0, paid_f - C * true / 100)
        if kind == "honest" and 0 < true < 100:
            acc["honest_wait"].append(max(0.0, true - min(best_ver, rep)) / rate)
    if abandoned_at is not None:
        acc["abandoned"] += 1
        # on certificates, an abandoned site surfaces when the project runs past its planned completion
        acc["detect_b"].append(min(T, max(abandoned_at, plan)) - abandoned_at)
        acc["detect_f"].append(acc["cur"].get("fp_seen", T - abandoned_at))
        acc["abandoned_paid_b"] += max(0.0, paid_b - C * true / 100)
        acc["abandoned_paid_f"] += max(0.0, paid_f - C * true / 100)
    acc["cur"] = {}


def _world(cfg: dict, seed: int) -> dict:
    rnd, obs_rnd = random.Random(seed), random.Random(seed * 7919 + 1)
    T = cfg["months"]
    acc = {"kinds": {"honest": 0, "optimistic": 0, "bad": 0}, "inspections": 0, "abandoned": 0, "cur": {},
           "ahead_b": [0.0] * T, "ahead_f": [0.0] * T, "honest_wait": [], "detect_b": [], "detect_f": [],
           "abandoned_paid_b": 0.0, "abandoned_paid_f": 0.0}
    for _ in range(cfg["projects"]):
        _project(cfg, rnd, obs_rnd, acc)
    cost = acc["inspections"] * cfg["inspection_cost_naira"]
    return {"seed": seed, "contractors": acc["kinds"], "abandoned_projects": acc["abandoned"], "inspections": acc["inspections"],
            "paid_ahead_end_base": acc["ahead_b"][-1], "paid_ahead_end_fp": acc["ahead_f"][-1],
            "exposure_avg_base": mean(acc["ahead_b"]), "exposure_avg_fp": mean(acc["ahead_f"]),
            "paid_on_abandoned_base": acc["abandoned_paid_b"], "paid_on_abandoned_fp": acc["abandoned_paid_f"],
            "abandon_detect_months_base": mean(acc["detect_b"]) if acc["detect_b"] else None,
            "abandon_detect_months_fp": mean(acc["detect_f"]) if acc["detect_f"] else None,
            "honest_payment_delay_months": mean(acc["honest_wait"]) if acc["honest_wait"] else 0.0, "inspection_cost": cost,
            "loss_avoided": acc["abandoned_paid_b"] - acc["abandoned_paid_f"],
            "series_base": acc["ahead_b"], "series_fp": acc["ahead_f"]}


def _stat(xs):
    xs = [x for x in xs if x is not None]
    return {"mean": round(mean(xs), 2), "min": round(min(xs), 2), "max": round(max(xs), 2), "n": len(xs)} if xs else None


def run(overrides: dict | None = None, worlds: int | None = None) -> dict:
    cfg = {**CONFIG, **(overrides or {})}
    ws = [_world(cfg, 1000 + i) for i in range(worlds or cfg["worlds"])]
    metrics = []
    for key, label, unit in (("exposure_avg", "Money paid ahead of physical work, on average", "naira"),
                             ("paid_ahead_end", "Money paid ahead of physical work at the end of the period", "naira"),
                             ("paid_on_abandoned", "Paid for work never done on abandoned projects", "naira"),
                             ("abandon_detect_months", "Months from a site being abandoned to someone noticing", "months")):
        b, f = [w[f"{key}_base"] for w in ws], [w[f"{key}_fp"] for w in ws]
        chg = [100 * (y - x) / x for x, y in zip(b, f) if x]  # worlds where the baseline lost nothing say nothing about change
        metrics.append({"key": key, "label": label, "unit": unit, "base": _stat(b), "fp": _stat(f), "change_pct": _stat(chg)})
    cost = [w["inspection_cost"] for w in ws]
    return {
        "config": cfg, "metrics": metrics,
        "tradeoffs": [{"key": "honest_delay", "label": "Extra wait for an honest contractor's payment", "unit": "months",
                       "value": _stat([w["honest_payment_delay_months"] for w in ws])},
                      {"key": "inspection_cost", "label": "Independent inspection cost", "unit": "naira", "value": _stat(cost)}],
        "loss_avoided": _stat([w["loss_avoided"] for w in ws]),
        "return_per_naira_inspected": _stat([w["loss_avoided"] / c if c else 0 for w, c in zip(ws, cost)]),
        "series": [{"month": t + 1, "ahead_base": round(mean(w["series_base"][t] for w in ws), 0),
                    "ahead_fp": round(mean(w["series_fp"][t] for w in ws), 0)} for t in range(cfg["months"])],
        "worlds": [{k: v for k, v in w.items() if not k.startswith("series")} for w in ws],
        "note": "SIMULATED. Parameters are illustrative assumptions, not measurements of any real programme. "
                "Return = money not paid for work never done on abandoned projects, per naira spent on inspections.",
    }


def sensitivity(cadences=(1, 2, 3, 4, 6), overrides: dict | None = None) -> list[dict]:
    out = []
    for k in cadences:
        r = run({**(overrides or {}), "inspect_every": k})
        m = {x["key"]: x for x in r["metrics"]}
        t = {x["key"]: x for x in r["tradeoffs"]}
        out.append({"inspect_every_months": k, "exposure_avg_fp": m["exposure_avg"]["fp"]["mean"],
                    "paid_on_abandoned_fp": m["paid_on_abandoned"]["fp"]["mean"],
                    "abandon_detect_months_fp": (m["abandon_detect_months"]["fp"] or {}).get("mean"),
                    "honest_delay_months": t["honest_delay"]["value"]["mean"], "inspection_cost": t["inspection_cost"]["value"]["mean"],
                    "return_per_naira_inspected": r["return_per_naira_inspected"]["mean"]})
    return out
