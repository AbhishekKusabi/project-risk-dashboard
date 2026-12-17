"""
risk_rules.py - The 5 rule-based alerts, plain-language explanations, and priority ranking.

Rules (from the proposal, section 4.2; thresholds from the Phase 1 plan):
  DELAY    Schedule delay       - an unfinished task is forecast to finish after its baseline
                                  finish because of its OWN slip (late start or longer remaining work).
  BLOCKED  Blocked activity     - a task should have started by the status date but can't,
                                  because a predecessor is not complete.
  FLOAT    Float consumption    - a delayed task has used >= threshold% of its baseline float
                                  (but still has float left).
  CRITICAL Critical-path impact - a delayed or blocked task has negative forecast float, so it
                                  pushes the project end date and/or a milestone.
  PROGRESS Progress deviation   - reported % complete is >= threshold points behind planned %.

Alerts go only on the task that CAUSES a problem, not on every downstream task it pushes.
The downstream effect is described in the explanation and counted in the priority score.
This keeps the alert list short and the false-alert rate low.

Priority score (0-100). A decision-support aid, not an objective measure of risk.
  Weights sum to 100 (defaults: float_w=40, reach_w=30, milestone_w=30):
    Float left      : forecast float <= 0 -> full; <= 2 days OR half or less of baseline float -> 62.5%;
                      3-5 days -> 25%; more -> 0
    Downstream reach: share of all other tasks that depend on this task x reach_w
    Milestone impact: (milestone_w / 3) points per working day of slip THIS task causes, capped at milestone_w
  High >= 60, Medium 30-59, Low < 30
"""

import networkx as nx
import pandas as pd

import cpm
from progress import finish_date

FLOAT_THRESHOLD = 0.5      # share of baseline float used (default)
PROGRESS_THRESHOLD = 20    # percentage points behind plan (default)

RULE_NAMES = {
    "DELAY": "Schedule delay", "BLOCKED": "Blocked activity", "FLOAT": "Float consumption",
    "CRITICAL": "Critical-path impact", "PROGRESS": "Progress deviation",
}
ALL_RULES = set(RULE_NAMES.keys())
DEFAULT_WEIGHTS = {"float": 40, "reach": 30, "milestone": 30}


def _days(n):
    return f"{n} working day" + ("" if n == 1 else "s")


def _fmt(date):
    return f"{date:%a %b} {date.day}"  # portable: %-d fails on Windows


def evaluate(baseline, fc, d, project_start,
             enabled_rules=None, float_threshold=None,
             progress_threshold=None, weights=None):
    """Run all (or a subset of) rules.

    Parameters
    ----------
    enabled_rules : set of rule codes, or None for all rules
    float_threshold : float in [0,1], fraction of float used before FLOAT fires (default 0.5)
    progress_threshold : int, points behind plan before PROGRESS fires (default 20)
    weights : dict with keys 'float', 'reach', 'milestone'; auto-normalised to 100

    Returns (alerts DataFrame sorted by priority, milestone forecast DataFrame, project_slip int).
    """
    if enabled_rules is None:
        enabled_rules = ALL_RULES
    if float_threshold is None:
        float_threshold = FLOAT_THRESHOLD
    if progress_threshold is None:
        progress_threshold = PROGRESS_THRESHOLD
    if weights is None:
        weights = DEFAULT_WEIGHTS

    # Normalise weights so they sum to 100
    _total_w = weights.get("float", 40) + weights.get("reach", 30) + weights.get("milestone", 30)
    if _total_w == 0:
        _total_w = 1
    w_float = weights.get("float", 40) / _total_w
    w_reach = weights.get("reach", 30) / _total_w
    w_ms = weights.get("milestone", 30) / _total_w

    g = cpm.build_graph(baseline)
    f = fc.set_index("task_id")
    n_others = max(len(f) - 1, 1)

    milestones = f[f["is_milestone"]]
    project_slip = int(f["f_EF"].max() - f["base_EF"].max())

    alerts = []
    for t, r in f.iterrows():
        if r["status"] == "complete":
            continue
        rules, text = [], []
        preds_open = [p for p in g.predecessors(t) if f.loc[p, "status"] != "complete"]
        blocked = r["status"] == "not_started" and r["base_ES"] < d and len(preds_open) > 0
        delayed = r["own_delay"] >= 1
        planned_finish = finish_date(project_start, r["base_EF"])
        new_finish = finish_date(project_start, r["f_EF"])

        if delayed and "DELAY" in enabled_rules:
            rules.append("DELAY")
            if r["status"] == "not_started":
                cause = f"should have started on {_fmt(cpm.workday(project_start, r['base_ES']))} but has not started"
            else:
                cause = f"has {_days(int(f.loc[t, 'f_EF'] - d))} of work left"
            text.append(f"{r['name']} {cause}. It is now forecast to finish {_fmt(new_finish)} "
                        f"instead of {_fmt(planned_finish)} ({_days(int(r['slip']))} late).")
        if blocked and "BLOCKED" in enabled_rules:
            rules.append("BLOCKED")
            names = ", ".join(f.loc[p, "name"] for p in preds_open)
            text.append(f"{r['name']} was planned to start {_fmt(cpm.workday(project_start, r['base_ES']))} "
                        f"but is waiting on: {names}. Earliest start is now "
                        f"{_fmt(cpm.workday(project_start, r['f_ES']))}.")
        if (delayed and r["base_TF"] > 0 and r["slip"] > 0 and r["f_float"] >= 0
                and r["slip"] >= float_threshold * r["base_TF"]
                and "FLOAT" in enabled_rules):
            rules.append("FLOAT")
            used = int(min(r["slip"], r["base_TF"]))
            text.append(f"It has used {used} of its {int(r['base_TF'])} float days "
                        f"({100 * used / r['base_TF']:.0f}%). {_days(int(r['f_float']))} of "
                        f"slack left before it delays the project end date.")

        downstream = nx.descendants(g, t)
        own_push = max(0, -int(r["f_float"])) if (delayed or blocked) else 0
        ms_hit = milestones[milestones.index.isin(downstream) & (milestones["slip"] > 0)].copy()
        ms_hit["caused"] = ms_hit["slip"].clip(upper=own_push)
        ms_hit = ms_hit[ms_hit["caused"] > 0]
        if (delayed or blocked) and r["f_float"] < 0 and "CRITICAL" in enabled_rules:
            rules.append("CRITICAL")
            parts = [f"{m['name']} by {_days(int(m['caused']))}" for _, m in ms_hit.iterrows()]
            text.append(f"This task is on the critical path. It pushes: {'; '.join(parts)}.")
        if (r["status"] == "in_progress"
                and r["planned_pct"] - r["pct"] >= progress_threshold
                and "PROGRESS" in enabled_rules):
            rules.append("PROGRESS")
            text.append(f"Reported {r['pct']:.0f}% complete, but the plan expected "
                        f"{r['planned_pct']:.0f}% by the status date "
                        f"({r['planned_pct'] - r['pct']:.0f} points behind).")
        if not rules:
            continue

        # Priority score
        fl = r["f_float"]
        tight = fl <= 2 or (r["base_TF"] > 0 and fl <= 0.5 * r["base_TF"])
        float_ratio = 1.0 if fl <= 0 else 0.625 if tight else 0.25 if fl <= 5 else 0.0
        float_pts = round(100 * w_float * float_ratio)
        reach_pts = round(100 * w_reach * len(downstream) / n_others)
        ms_slip = int(ms_hit["caused"].max()) if not ms_hit.empty else 0
        ms_pts = min(round(100 * w_ms), round(100 * w_ms / 3 * ms_slip))
        score = float_pts + reach_pts + ms_pts
        priority = "High" if score >= 60 else "Medium" if score >= 30 else "Low"

        alerts.append({
            "task_id": t, "task": r["name"], "priority": priority, "score": score,
            "rules": ", ".join(RULE_NAMES[x] for x in rules), "rule_codes": rules,
            "slip_days": int(r["slip"]), "forecast_float": int(fl),
            "downstream_tasks": len(downstream), "milestone_slip_days": ms_slip,
            "explanation": " ".join(text),
        })

    alerts_df = pd.DataFrame(alerts)
    if not alerts_df.empty:
        alerts_df = alerts_df.sort_values(["score", "slip_days"], ascending=False).reset_index(drop=True)

    ms_df = pd.DataFrame([{
        "milestone": m["name"],
        "baseline_date": finish_date(project_start, m["base_EF"]),
        "forecast_date": finish_date(project_start, m["f_EF"]),
        "slip_days": int(m["slip"]),
    } for _, m in milestones.iterrows()])
    return alerts_df, ms_df, project_slip
