"""
evaluate.py - Run every test scenario, compare against the expected results, and score the targets.

Usage:  python evaluate.py            (summary + per-scenario results)
        python evaluate.py S4         (full alert list for one scenario)

Metrics (proposal section 6):
  Delay detection  = expected alert tasks that were flagged / all expected alert tasks   (target >= 90%)
  False-alert rate = flagged tasks that were NOT expected / all flagged tasks           (target <= 15%)
  Milestone impact = |forecast project slip - expected slip| <= 1 working day           (target: all)
  Rule match       = flagged tasks whose rules exactly match the expected rules (extra detail)
"""
import sys
from pathlib import Path

import pandas as pd

import cpm
import progress as pg
import risk_rules
from scenarios import PROJECTS, SCENARIOS

ROOT = Path(__file__).resolve().parent


def run_scenario(sc, rule_cfg=None):
    proj = PROJECTS[sc["project"]]
    baseline = cpm.compute_cpm(cpm.load_tasks(ROOT / "data" / f"{sc['project']}.csv"))
    d = pg.status_day(proj["start"], proj["status_date"])
    prog = pg.apply_overrides(pg.on_plan_progress(baseline, d), sc["overrides"])
    fc = pg.forecast(baseline, prog, d)
    kw = rule_cfg if rule_cfg is not None else {}
    alerts, milestones, slip = risk_rules.evaluate(baseline, fc, d, proj["start"], **kw)
    return alerts, milestones, slip, fc


def score_all(verbose=True):
    rows = []
    tot_expected = tot_detected = tot_flagged = tot_false = 0
    for sc in SCENARIOS:
        alerts, _, slip, _ = run_scenario(sc)
        got = {} if alerts.empty else dict(zip(alerts["task_id"], map(set, alerts["rule_codes"])))
        exp = sc["expected"]
        detected = [t for t in exp if t in got]
        false = [t for t in got if t not in exp]
        exact = [t for t in exp if got.get(t) == exp[t]]
        tot_expected += len(exp); tot_detected += len(detected)
        tot_flagged += len(got); tot_false += len(false)
        ms_ok = abs(slip - sc["expected_project_slip"]) <= 1
        rows.append({
            "scenario": sc["id"], "title": sc["title"],
            "expected_tasks": len(exp), "detected": len(detected), "false_alerts": len(false),
            "rules_exact": f"{len(exact)}/{len(exp)}",
            "expected_slip": sc["expected_project_slip"], "forecast_slip": slip,
            "milestone_ok": ms_ok,
            "pass": len(detected) == len(exp) and not false and ms_ok and len(exact) == len(exp),
        })
    res = pd.DataFrame(rows)
    detection = tot_detected / tot_expected if tot_expected else 1.0
    false_rate = tot_false / tot_flagged if tot_flagged else 0.0
    summary = pd.DataFrame([
        {"metric": "Delay detection", "target": ">= 90%", "result": f"{detection:.0%}",
         "met": detection >= 0.9},
        {"metric": "False-alert rate", "target": "<= 15%", "result": f"{false_rate:.0%}",
         "met": false_rate <= 0.15},
        {"metric": "Milestone forecast within 1 day", "target": "all scenarios",
         "result": f"{res['milestone_ok'].sum()}/{len(res)}", "met": bool(res["milestone_ok"].all())},
    ])
    if verbose:
        print(res.to_string(index=False))
        print()
        print(summary.to_string(index=False))
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    res.to_csv(out / "scenario_results.csv", index=False)
    summary.to_csv(out / "evaluation_summary.csv", index=False)
    return res, summary


def show(sid):
    sc = next(s for s in SCENARIOS if s["id"] == sid)
    alerts, ms, slip, _ = run_scenario(sc)
    print(f"{sc['id']}: {sc['title']}\nExpected: {sc['why']}\n")
    if alerts.empty:
        print("No alerts.")
    for a in alerts.itertuples():
        print(f"[{a.priority} {a.score}] {a.task_id} {a.task} | {a.rules}\n    {a.explanation}\n")
    print(ms.to_string(index=False))
    print(f"Project finish slip: {slip} working days")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(sys.argv[1])
    else:
        score_all()
