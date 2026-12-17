"""
progress.py - Progress data and schedule recalculation from a status date.

The status day `d` is the working-day number of the status date. Work is reported as of the
START of day d (days 0 .. d-1 are in the past).

Recalculation (forecast) rules, applied to tasks in dependency order:
  complete     : forecast dates = actual dates
  in_progress  : forecast start = actual start; forecast finish = d + remaining days
  not_started  : forecast start = max(d, latest forecast finish of predecessors);
                 forecast finish = forecast start + duration

A backward pass then runs against the BASELINE finish date, so forecast float can go negative.
Negative float means the task is now pushing the project past its planned end date.
"""

import numpy as np
import pandas as pd
import networkx as nx

import cpm


def status_day(project_start, status_date):
    """Working days between project start and status date (Mon-Fri)."""
    return int(np.busday_count(np.datetime64(project_start, "D"), np.datetime64(status_date, "D")))


def on_plan_progress(baseline, d):
    """Progress table assuming every task is exactly on plan at status day d."""
    rows = []
    for r in baseline.itertuples():
        if r.EF <= d:
            row = dict(status="complete", actual_start=r.ES, actual_finish=r.EF, pct=100, remaining=0)
        elif r.ES >= d:
            row = dict(status="not_started", actual_start=None, actual_finish=None, pct=0,
                       remaining=r.duration)
        else:
            row = dict(status="in_progress", actual_start=r.ES, actual_finish=None,
                       pct=round(100 * (d - r.ES) / r.duration), remaining=r.EF - d)
        rows.append({"task_id": r.task_id, **row})
    return pd.DataFrame(rows)


def apply_overrides(progress, overrides):
    """Apply a scenario's injected deviations to the on-plan progress table."""
    p = progress.set_index("task_id").astype(object)
    for tid, changes in overrides.items():
        for k, v in changes.items():
            p.loc[tid, k] = v
        if p.loc[tid, "status"] == "not_started":
            p.loc[tid, ["actual_start", "actual_finish", "pct"]] = [None, None, 0]
    return p.reset_index()


def planned_pct(es, ef, d):
    """How complete a task SHOULD be at status day d according to the baseline."""
    if d <= es:
        return 0.0
    if d >= ef or ef == es:
        return 100.0
    return 100.0 * (d - es) / (ef - es)


def forecast(baseline, progress, d):
    """Recalculate the schedule from the status date. Returns one row per task."""
    g = cpm.build_graph(baseline)
    base = baseline.set_index("task_id")
    prog = progress.set_index("task_id")
    order = list(nx.topological_sort(g))
    planned_finish = int(base["EF"].max())

    f_es, f_ef = {}, {}
    for t in order:
        st = prog.loc[t, "status"]
        dur = int(base.loc[t, "duration"])
        pred_finish = max((f_ef[p] for p in g.predecessors(t)), default=0)
        if st == "complete":
            f_es[t] = int(prog.loc[t, "actual_start"])
            f_ef[t] = int(prog.loc[t, "actual_finish"])
        elif st == "in_progress":
            f_es[t] = int(prog.loc[t, "actual_start"])
            f_ef[t] = d + int(prog.loc[t, "remaining"])
        else:
            f_es[t] = max(d, pred_finish)
            f_ef[t] = f_es[t] + dur

    # Backward pass against the baseline end date (the commitment we are measuring against).
    f_ls, f_lf = {}, {}
    for t in reversed(order):
        f_lf[t] = min((f_ls[s] for s in g.successors(t)), default=planned_finish)
        f_ls[t] = f_lf[t] - int(base.loc[t, "duration"])

    rows = []
    for t in order:
        b = base.loc[t]
        pred_finish = max((f_ef[p] for p in g.predecessors(t)), default=0)
        # Delay the task causes itself, beyond what its predecessors pushed onto it.
        own_delay = f_ef[t] - max(int(b["EF"]), pred_finish + int(b["duration"]))
        rows.append({
            "task_id": t, "name": b["name"], "duration": int(b["duration"]),
            "is_milestone": bool(b["is_milestone"]),
            "status": prog.loc[t, "status"], "pct": float(prog.loc[t, "pct"]),
            "planned_pct": planned_pct(int(b["ES"]), int(b["EF"]), d),
            "base_ES": int(b["ES"]), "base_EF": int(b["EF"]), "base_TF": int(b["TF"]),
            "base_critical": bool(b["critical"]),
            "f_ES": f_es[t], "f_EF": f_ef[t], "f_LF": f_lf[t],
            "f_float": f_lf[t] - f_ef[t],
            "slip": f_ef[t] - int(b["EF"]),
            "own_delay": max(own_delay, 0),
        })
    return pd.DataFrame(rows)


def finish_date(project_start, finish_day, is_milestone=False):
    """Calendar date for a finish day number (same convention as cpm.add_dates)."""
    return cpm.workday(project_start, max(finish_day - 1, 0))
