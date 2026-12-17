"""Week 3 tests: recalculation, the 5 rules, ranking, and the scenario targets."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cpm  # noqa: E402
import progress as pg  # noqa: E402
import evaluate  # noqa: E402
from scenarios import SCENARIOS  # noqa: E402


def _scenario(sid):
    return evaluate.run_scenario(next(s for s in SCENARIOS if s["id"] == sid))


def test_status_days():
    assert pg.status_day("2026-11-02", "2026-11-30") == 20
    assert pg.status_day("2026-11-09", "2026-11-30") == 15


def test_on_plan_forecast_equals_baseline():
    base = cpm.compute_cpm(cpm.load_tasks(ROOT / "data" / "software_release.csv"))
    fc = pg.forecast(base, pg.on_plan_progress(base, 20), 20)
    assert (fc["slip"] == 0).all()
    assert (fc["own_delay"] == 0).all()


def test_every_scenario_matches_expected():
    res, summary = evaluate.score_all(verbose=False)
    assert res["pass"].all(), res[~res["pass"]]
    assert summary["met"].all()


def test_critical_delay_ranks_above_noncritical():
    alerts, *_ = _scenario("S8")
    assert list(alerts["task_id"])[0] == "T09"
    assert alerts.iloc[0]["priority"] == "High"


def test_milestone_slip_credited_only_to_its_cause():
    alerts, *_ = _scenario("S8")
    a = alerts.set_index("task_id")
    assert a.loc["T09", "milestone_slip_days"] == 3
    assert a.loc["T08", "milestone_slip_days"] == 0
    assert a.loc["T16", "milestone_slip_days"] == 0
    assert a.loc["T16", "priority"] == "Low"


def test_every_alert_has_explanation():
    for sc in SCENARIOS:
        alerts, *_ = evaluate.run_scenario(sc)
        if not alerts.empty:
            assert alerts["explanation"].str.len().min() > 30
