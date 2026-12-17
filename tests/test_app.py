"""Dashboard smoke test: every scenario renders without errors (needs `pip install streamlit plotly`)."""
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
from scenarios import SCENARIOS  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.mark.parametrize("sid", [s["id"] for s in SCENARIOS])
def test_dashboard_renders(sid):
    sc = next(s for s in SCENARIOS if s["id"] == sid)
    at = st_testing.AppTest.from_file(APP, default_timeout=60).run()
    # sidebar.selectbox[0] = Project, sidebar.selectbox[1] = Scenario
    at.sidebar.selectbox[0].select(sc["project"]).run()
    at.sidebar.selectbox[1].select(sid).run()
    assert not at.exception, at.exception
    # caption containing the scenario id appears somewhere on the page
    assert any(sid in cap.value for cap in at.caption)
