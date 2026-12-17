"""Validation tests: the engine must match the hand-calculated answer keys exactly (target: 100%)."""

from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import cpm  # noqa: E402

DATA = ROOT / "data"
COLS = ["ES", "EF", "LS", "LF", "TF", "critical"]


@pytest.mark.parametrize("case", ["validation_case1", "validation_case2"])
def test_matches_hand_calculation(case):
    result = cpm.compute_cpm(cpm.load_tasks(DATA / f"{case}.csv")).set_index("task_id")
    expected = pd.read_csv(DATA / f"{case}_expected.csv", dtype={"task_id": str}).set_index("task_id")
    for col in COLS:
        for tid in expected.index:
            assert result.loc[tid, col] == expected.loc[tid, col], f"{case} {tid} {col}"


def test_case1_critical_path_and_length():
    r = cpm.compute_cpm(cpm.load_tasks(DATA / "validation_case1.csv"))
    assert cpm.critical_path(r) == ["A", "B", "D", "G", "H"]
    assert cpm.project_duration(r) == 18


def test_parallel_critical_paths_both_flagged():
    r = cpm.compute_cpm(cpm.load_tasks(DATA / "validation_case2.csv"))
    assert set(cpm.critical_path(r)) == {"S", "P", "Q", "R", "M"}


def test_float_never_negative_on_baseline():
    for f in ["software_release.csv", "office_fitout.csv"]:
        r = cpm.compute_cpm(cpm.load_tasks(DATA / f))
        assert (r["TF"] >= 0).all()
        assert r["critical"].any()


def test_dates_skip_weekends():
    # Fri 2026-11-06 + 1 working day = Mon 2026-11-09
    assert str(cpm.workday("2026-11-06", 1)) == "2026-11-09"
    r = cpm.schedule(DATA / "validation_case1.csv", "2026-11-02")  # a Monday
    a = r.set_index("task_id").loc["A"]
    assert str(a["early_start_date"]) == "2026-11-02"
    assert str(a["early_finish_date"]) == "2026-11-04"  # 3 days: Mon, Tue, Wed


def test_milestone_dated_when_predecessor_finishes():
    r = cpm.schedule(DATA / "validation_case2.csv", "2026-11-02").set_index("task_id")
    # R occupies days 3-4 (Thu-Fri); the Finish milestone must share R's finish date.
    assert r.loc["M", "early_finish_date"] == r.loc["R", "early_finish_date"]
    assert str(r.loc["S", "early_start_date"]) == "2026-11-02"


def test_no_dangling_milestones_in_project_data():
    # Every milestone except the final one should drive something, otherwise its float is meaningless.
    for f in ["software_release.csv", "office_fitout.csv"]:
        r = cpm.compute_cpm(cpm.load_tasks(DATA / f))
        ms = r[r["is_milestone"] & (r["EF"] < r["EF"].max())]
        assert (ms["TF"] < 20).all(), f


def test_cycle_is_rejected(tmp_path):
    p = tmp_path / "loop.csv"
    p.write_text("task_id,name,duration,predecessors,is_milestone\n"
                 "X,x,1,Y,False\nY,y,1,X,False\n")
    with pytest.raises(ValueError, match="loop"):
        cpm.compute_cpm(cpm.load_tasks(p))


def test_unknown_predecessor_is_rejected(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("task_id,name,duration,predecessors,is_milestone\nX,x,1,Z,False\n")
    with pytest.raises(ValueError, match="unknown predecessor"):
        cpm.load_tasks(p)
