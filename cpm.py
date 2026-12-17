"""
cpm.py - Critical Path Method (CPM) scheduling engine for the EM-293 prototype.

Scheduling assumptions (from the Phase 1 plan):
  1. Dependencies are finish-to-start (FS) only, with no lag.
  2. Durations are whole working days. Milestones have duration 0.
  3. The calendar is Monday-Friday (no holidays).
  4. A task is critical when its total float is 0.

Day-number convention (the same one used in most textbooks):
  - Day numbers are working-day OFFSETS from the project start. The first task starts at 0.
  - EF = ES + duration. A 3-day task with ES=0 has EF=3 (it occupies days 0, 1, 2).
  - A successor's ES = the largest EF among its predecessors.
  - Calendar start date = project start + ES working days.
  - Calendar finish date = the last working day the task occupies (start + duration - 1).
  - A milestone takes no time, so it is dated at the END of the day its predecessors
    finish (day ES - 1). A milestone at day 0 (project kickoff) is dated on the start date.
"""

import numpy as np
import pandas as pd
import networkx as nx


# ---------------------------------------------------------------------------
# 1. Loading and checking the data
# ---------------------------------------------------------------------------

def load_tasks(path):
    """Read a task CSV and return a clean DataFrame.

    Required columns: task_id, name, duration, predecessors, is_milestone.
    'predecessors' is a semicolon-separated list of task_ids (blank if none).
    """
    df = pd.read_csv(path, dtype={"task_id": str, "predecessors": str})
    df["predecessors"] = df["predecessors"].fillna("").apply(
        lambda s: [p.strip() for p in s.split(";") if p.strip()]
    )
    df["duration"] = df["duration"].astype(int)
    df["is_milestone"] = df["is_milestone"].astype(str).str.lower().eq("true")
    validate_tasks(df)
    return df


def validate_tasks(df):
    """Stop early with a clear message if the input can't be scheduled."""
    ids = set(df["task_id"])
    if len(ids) != len(df):
        raise ValueError("Duplicate task_id values in the input.")
    if (df["duration"] < 0).any():
        raise ValueError("Durations must be 0 or more.")
    for _, row in df.iterrows():
        for p in row["predecessors"]:
            if p not in ids:
                raise ValueError(f"Task {row['task_id']} lists unknown predecessor '{p}'.")
    bad_ms = df[df["is_milestone"] & (df["duration"] != 0)]
    if not bad_ms.empty:
        raise ValueError(f"Milestones must have duration 0: {list(bad_ms['task_id'])}")


def build_graph(df):
    """Turn the task table into a directed graph: an edge P -> T means P must finish before T starts."""
    g = nx.DiGraph()
    for _, row in df.iterrows():
        g.add_node(row["task_id"], duration=row["duration"])
    for _, row in df.iterrows():
        for p in row["predecessors"]:
            g.add_edge(p, row["task_id"])
    if not nx.is_directed_acyclic_graph(g):
        cycle = nx.find_cycle(g)
        raise ValueError(f"Dependency loop found, so no schedule is possible: {cycle}")
    return g


# ---------------------------------------------------------------------------
# 2. CPM calculations
# ---------------------------------------------------------------------------

def compute_cpm(df):
    """Run the forward and backward passes.

    Returns a copy of df with these columns added:
      ES, EF  - early start / early finish (day numbers)
      LS, LF  - late start / late finish (day numbers)
      TF      - total float = LS - ES (days the task can slip without delaying the project)
      critical - True when TF == 0
    """
    g = build_graph(df)
    dur = nx.get_node_attributes(g, "duration")
    order = list(nx.topological_sort(g))  # every task appears after all its predecessors

    # Forward pass: earliest each task can start and finish.
    es, ef = {}, {}
    for t in order:
        preds = list(g.predecessors(t))
        es[t] = max((ef[p] for p in preds), default=0)
        ef[t] = es[t] + dur[t]

    project_finish = max(ef.values())

    # Backward pass: latest each task can finish and start without delaying the project.
    ls, lf = {}, {}
    for t in reversed(order):
        succs = list(g.successors(t))
        lf[t] = min((ls[s] for s in succs), default=project_finish)
        ls[t] = lf[t] - dur[t]

    out = df.copy()
    out["ES"] = out["task_id"].map(es)
    out["EF"] = out["task_id"].map(ef)
    out["LS"] = out["task_id"].map(ls)
    out["LF"] = out["task_id"].map(lf)
    out["TF"] = out["LS"] - out["ES"]
    out["critical"] = out["TF"] == 0
    return out


def critical_path(cpm_df):
    """Critical task IDs in schedule order."""
    crit = cpm_df[cpm_df["critical"]].sort_values(["ES", "EF"])
    return list(crit["task_id"])


def project_duration(cpm_df):
    """Total project length in working days."""
    return int(cpm_df["EF"].max())


# ---------------------------------------------------------------------------
# 3. Converting day numbers to calendar dates (Mon-Fri)
# ---------------------------------------------------------------------------

def workday(start_date, offset):
    """The date that is `offset` working days after start_date (start_date is rolled to a weekday)."""
    d = np.busday_offset(np.datetime64(start_date, "D"), int(offset), roll="forward")
    return pd.Timestamp(d).date()


def add_dates(cpm_df, project_start):
    """Add calendar dates using the day-number convention described at the top of this file."""
    out = cpm_df.copy()

    def start_day(start, dur):
        # Milestones sit at the end of the previous day (see top of file).
        return max(start - 1, 0) if dur == 0 else start

    def finish_day(start, dur):
        return start_day(start, dur) if dur == 0 else start + dur - 1

    for prefix, col in [("early", "ES"), ("late", "LS")]:
        out[f"{prefix}_start_date"] = out.apply(
            lambda r: workday(project_start, start_day(r[col], r["duration"])), axis=1)
        out[f"{prefix}_finish_date"] = out.apply(
            lambda r: workday(project_start, finish_day(r[col], r["duration"])), axis=1)
    return out


def schedule(path, project_start):
    """One call to go from a CSV file to a fully dated CPM table."""
    return add_dates(compute_cpm(load_tasks(path)), project_start)
