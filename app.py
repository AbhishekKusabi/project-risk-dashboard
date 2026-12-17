"""
app.py - Streamlit dashboard for the Project Delivery Risk Early-Warning System (EM-293).

Run locally:   streamlit run app.py
Then open the address it prints (usually http://localhost:8501).
"""
import io
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import cpm
import evaluate
import progress as pg
import risk_rules
from scenarios import CHARTERS, PROJECTS, SCENARIOS

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Project Risk Early-Warning", page_icon="⚠️", layout="wide")

# ── Constants ─────────────────────────────────────────────────────────────────
PRIORITY_COLOR = {"High": "red", "Medium": "orange", "Low": "blue"}
PROJECT_LABEL = {"software_release": "Software Release", "office_fitout": "Office Fit-Out"}
STATUS_DISPLAY = ["Not started", "In progress", "Done", "Blocked"]
STATUS_MAP = {
    "Not started": "not_started", "In progress": "in_progress",
    "Done": "complete", "Blocked": "not_started",
}
STATUS_REVERSE = {"complete": "Done", "in_progress": "In progress", "not_started": "Not started"}
CSV_TEMPLATE = (
    "task_id,name,duration,predecessors,is_milestone\n"
    "T01,Project start,0,,TRUE\n"
    "T02,First task,5,T01,FALSE\n"
    "T03,Second task,3,T02,FALSE\n"
    "M01,Milestone,0,T03,TRUE\n"
)


# ── Helpers ───────────────────────────────────────────────────────────────────
def nice(d, weekday=False, year=True):
    """Format a date like 'Mon Nov 30, 2026' (works on Windows, unlike %-d)."""
    d = pd.Timestamp(d)
    return (f"{d:%a} " if weekday else "") + f"{d:%b} {d.day}" + (f", {d.year}" if year else "")


def ts(project_start, day):
    return pd.Timestamp(cpm.workday(project_start, day))


# ── Cache ─────────────────────────────────────────────────────────────────────
@st.cache_data
def load_sample(sid, enabled_tuple, float_thr, prog_thr, w_f, w_r, w_m):
    sc = next(s for s in SCENARIOS if s["id"] == sid)
    _t = w_f + w_r + w_m or 1
    _wf = round(100 * w_f / _t)
    _wr = round(100 * w_r / _t)
    rule_cfg = dict(
        enabled_rules=set(enabled_tuple),
        float_threshold=float_thr / 100,
        progress_threshold=prog_thr,
        weights={"float": _wf, "reach": _wr, "milestone": 100 - _wf - _wr},
    )
    alerts, milestones, slip, fc = evaluate.run_scenario(sc, rule_cfg)
    return sc, alerts, milestones, slip, fc


@st.cache_data
def test_results():
    return evaluate.score_all(verbose=False)


@st.cache_data
def parse_csv(csv_bytes):
    """Parse and validate uploaded CSV. Returns (baseline_df, error_str)."""
    try:
        df = pd.read_csv(
            io.StringIO(csv_bytes.decode("utf-8", errors="replace")),
            dtype={"task_id": str, "predecessors": str},
        )
        required = {"task_id", "name", "duration", "predecessors", "is_milestone"}
        missing = required - set(df.columns)
        if missing:
            return None, (
                f"Missing required columns: {sorted(missing)}. "
                "Download the CSV template to see the expected format."
            )
        df["predecessors"] = df["predecessors"].fillna("").apply(
            lambda s: [p.strip() for p in s.split(";") if p.strip()]
        )
        df["duration"] = pd.to_numeric(df["duration"], errors="coerce")
        if df["duration"].isna().any():
            bad = df[df["duration"].isna()]["task_id"].tolist()
            return None, f"Non-numeric duration in tasks: {bad}"
        df["duration"] = df["duration"].astype(int)
        df["is_milestone"] = df["is_milestone"].astype(str).str.lower().eq("true")
        cpm.validate_tasks(df)   # raises ValueError on duplicate ids, missing preds, neg duration
        cpm.build_graph(df)      # raises ValueError on cycles
        return cpm.compute_cpm(df), None
    except ValueError as e:
        return None, str(e)
    except Exception as e:
        return None, f"Could not read file: {e}"


# ── Session-state defaults ────────────────────────────────────────────────────
_DEFAULTS = {
    "rule_DELAY": True, "rule_BLOCKED": True, "rule_FLOAT": True,
    "rule_CRITICAL": True, "rule_PROGRESS": True,
    "float_thr": 50, "prog_thr": 20,
    "w_float": 40, "w_reach": 30, "w_ms": 30,
}
for _k, _v in _DEFAULTS.items():
    st.session_state.setdefault(_k, _v)


# ── SIDEBAR ───────────────────────────────────────────────────────────────────
st.sidebar.title("⚠️ Early-Warning System")
st.sidebar.caption("EM-293 Independent Study · Tufts University")
st.sidebar.markdown("---")

# --- Project source ---
uploaded_csv = st.sidebar.file_uploader(
    "Upload project CSV", type="csv",
    help="Upload your own project to analyze. Leave empty to use the sample projects.")
st.sidebar.download_button(
    "⬇ Download CSV template", CSV_TEMPLATE,
    "em293_template.csv", "text/csv", use_container_width=True)
st.sidebar.markdown("---")

UPLOAD_MODE = uploaded_csv is not None

if not UPLOAD_MODE:
    project_key = st.sidebar.selectbox(
        "Project", list(PROJECT_LABEL), format_func=PROJECT_LABEL.get)
    project_scenarios = [s for s in SCENARIOS if s["project"] == project_key]
    scenario_labels = {s["id"]: f"{s['id']} · {s['title']}" for s in project_scenarios}
    sid = st.sidebar.selectbox(
        "Scenario", list(scenario_labels), format_func=scenario_labels.get)
    proj_meta = PROJECTS[project_key]
    sc_meta = next(s for s in SCENARIOS if s["id"] == sid)
    st.sidebar.markdown(f"**Status date:** {nice(proj_meta['status_date'], weekday=True)}")
    st.sidebar.info(sc_meta["why"])
else:
    upload_name = st.sidebar.text_input(
        "Project name", placeholder="My Project")
    _col_a, _col_b = st.sidebar.columns(2)
    upload_start = _col_a.date_input("Start date", value=pd.Timestamp("2026-11-02").date())
    upload_status = _col_b.date_input("Status date", value=pd.Timestamp("2026-11-30").date())

st.sidebar.markdown("---")

# --- Rule settings ---
st.sidebar.markdown("**Alert rules**")
for _code in risk_rules.RULE_NAMES:
    st.sidebar.checkbox(risk_rules.RULE_NAMES[_code], key=f"rule_{_code}")

st.sidebar.markdown("**Thresholds**")
st.sidebar.slider(
    "Float threshold", 10, 90, step=5, format="%d%%", key="float_thr",
    help="% of baseline float used before the Float consumption rule fires.")
st.sidebar.slider(
    "Progress threshold (pts)", 5, 40, step=5, key="prog_thr",
    help="Points behind planned % before the Progress deviation rule fires.")

with st.sidebar.expander("Advanced – scoring weights"):
    st.slider("Float importance", 0, 100, step=5, key="w_float")
    st.slider("Reach importance", 0, 100, step=5, key="w_reach")
    st.slider("Milestone importance", 0, 100, step=5, key="w_ms")
    _total_w = st.session_state.w_float + st.session_state.w_reach + st.session_state.w_ms
    if _total_w == 0:
        st.error("Weights must not all be zero.")
    else:
        _wf = round(100 * st.session_state.w_float / _total_w)
        _wr = round(100 * st.session_state.w_reach / _total_w)
        _wm = 100 - _wf - _wr
        st.caption(f"Normalized → Float {_wf} / Reach {_wr} / Milestone {_wm} = 100")

# --- Save / load rules ---
def _current_cfg():
    _t = st.session_state.w_float + st.session_state.w_reach + st.session_state.w_ms or 1
    _wf = round(100 * st.session_state.w_float / _t)
    _wr = round(100 * st.session_state.w_reach / _t)
    return {
        "enabled_rules": [c for c in risk_rules.RULE_NAMES if st.session_state[f"rule_{c}"]],
        "float_threshold": st.session_state.float_thr / 100,
        "progress_threshold": st.session_state.prog_thr,
        "weights": {"float": _wf, "reach": _wr, "milestone": 100 - _wf - _wr},
    }

def _on_rules_uploaded():
    _f = st.session_state.get("rules_loader")
    if _f is None:
        return
    try:
        _cfg = json.loads(_f.getvalue().decode("utf-8"))
        _er = set(_cfg.get("enabled_rules", list(risk_rules.RULE_NAMES.keys())))
        for _c in risk_rules.RULE_NAMES:
            st.session_state[f"rule_{_c}"] = _c in _er
        st.session_state["float_thr"] = int(_cfg.get("float_threshold", 0.5) * 100)
        st.session_state["prog_thr"] = int(_cfg.get("progress_threshold", 20))
        _w = _cfg.get("weights", {"float": 40, "reach": 30, "milestone": 30})
        st.session_state["w_float"] = _w.get("float", 40)
        st.session_state["w_reach"] = _w.get("reach", 30)
        st.session_state["w_ms"] = _w.get("milestone", 30)
    except Exception as _e:
        st.session_state["_rules_load_error"] = str(_e)

_rc1, _rc2 = st.sidebar.columns(2)
_rc1.download_button(
    "💾 Save rules", json.dumps(_current_cfg(), indent=2),
    "rule_settings.json", "application/json", use_container_width=True)
_rc2.file_uploader(
    "📂 Load rules", type="json", label_visibility="collapsed",
    key="rules_loader", on_change=_on_rules_uploaded)
if st.session_state.get("_rules_load_error"):
    st.sidebar.error(f"Could not load rules: {st.session_state.pop('_rules_load_error')}")

with st.sidebar.expander("Alert rules and thresholds"):
    st.markdown(
        "- **Schedule delay**: forecast finish later than baseline, caused by this task\n"
        "- **Blocked activity**: should have started, but a predecessor isn't done\n"
        "- **Float consumption**: ≥ threshold % of float used\n"
        "- **Critical-path impact**: negative float, so a milestone moves\n"
        "- **Progress deviation**: ≥ threshold points behind plan\n\n"
        "**Priority score (0–100):** float importance + downstream reach + milestone impact. "
        "High ≥ 60, Medium 30–59, Low < 30."
    )
st.sidebar.caption("All data is simulated for testing. Scores support decisions; "
                   "they are not an objective measure of risk.")


# ── Shared rule-cfg (built from sidebar state) ────────────────────────────────
_enabled_tuple = tuple(sorted(
    c for c in risk_rules.RULE_NAMES if st.session_state[f"rule_{c}"]))
_total_w = st.session_state.w_float + st.session_state.w_reach + st.session_state.w_ms or 1
_wf_norm = round(100 * st.session_state.w_float / _total_w)
_wr_norm = round(100 * st.session_state.w_reach / _total_w)
_rule_cfg = dict(
    enabled_rules=set(_enabled_tuple),
    float_threshold=st.session_state.float_thr / 100,
    progress_threshold=st.session_state.prog_thr,
    weights={"float": _wf_norm, "reach": _wr_norm, "milestone": 100 - _wf_norm - _wr_norm},
)


# ── Load data (sample mode) ───────────────────────────────────────────────────
if not UPLOAD_MODE:
    sc, alerts, milestones, project_slip, fc = load_sample(
        sid, _enabled_tuple,
        st.session_state.float_thr, st.session_state.prog_thr,
        st.session_state.w_float, st.session_state.w_reach, st.session_state.w_ms,
    )
    proj = PROJECTS[sc["project"]]
    start = proj["start"]
    status_date_str = proj["status_date"]
    project_title = PROJECT_LABEL[sc["project"]]
    charter_data = CHARTERS.get(sc["project"])
    edit_df_upload = None
    _editor_key = None
else:
    # ── Upload mode: parse CSV ────────────────────────────────────────────────
    _csv_bytes = uploaded_csv.getvalue()
    _baseline, _parse_error = parse_csv(_csv_bytes)
    if _parse_error:
        st.error(f"**CSV validation failed:** {_parse_error}")
        st.stop()

    start = upload_start.isoformat()
    status_date_str = upload_status.isoformat()
    project_title = upload_name or "My Project"
    charter_data = None
    _d = pg.status_day(start, status_date_str)

    # Build initial editor dataframe (on-plan progress as baseline)
    _init_prog = pg.on_plan_progress(_baseline, _d)
    edit_df_upload = _baseline[["task_id", "name", "duration"]].copy()
    edit_df_upload["Status"] = (
        _init_prog.set_index("task_id")["status"].map(STATUS_REVERSE).values)
    edit_df_upload["Remaining days"] = (
        _init_prog.set_index("task_id")["remaining"].astype(int).values)
    _editor_key = f"prog_{uploaded_csv.name}_{uploaded_csv.size}_{start}_{status_date_str}"

    # Dummy placeholder (fc/alerts computed after the editor below)
    sc = {"id": "LIVE", "project": "upload", "title": project_title}
    proj = {"start": start, "status_date": status_date_str}
    fc = alerts = milestones = project_slip = None


# ── HEADER ────────────────────────────────────────────────────────────────────
st.title(f"{project_title}: Delivery Risk Dashboard")
if not UPLOAD_MODE:
    st.caption(f"Scenario {sc['id']}: {sc['title']}")
else:
    st.caption("Live analysis · edit progress in the table below, then view results in the tabs.")


# ── Upload mode: progress editor (must run before KPIs so fc is ready) ────────
if UPLOAD_MODE:
    with st.expander("📊 Live progress input", expanded=True):
        st.caption(
            "Edit **Status** and **Remaining days**. "
            "% complete is calculated automatically from remaining days (remaining ÷ duration). "
            "Remaining days is the source of truth for forecasting.")
        edited = st.data_editor(
            edit_df_upload,
            key=_editor_key,
            column_config={
                "task_id": st.column_config.TextColumn("ID", disabled=True),
                "name": st.column_config.TextColumn("Task", disabled=True),
                "duration": st.column_config.NumberColumn("Baseline days", disabled=True),
                "Status": st.column_config.SelectboxColumn(
                    "Status", options=STATUS_DISPLAY, required=True),
                "Remaining days": st.column_config.NumberColumn(
                    "Remaining days", min_value=0, step=1, format="%d d"),
            },
            hide_index=True,
            use_container_width=True,
        )

    # Validate inputs
    _prog_errors = []
    for _, _row in edited.iterrows():
        if int(_row.get("Remaining days", 0)) < 0:
            _prog_errors.append(f"**{_row['task_id']}**: remaining days cannot be negative.")
    for _err in _prog_errors:
        st.error(_err)

    # Build progress from editor values (remaining days → pct)
    _prog_rows = []
    for _, _row in edited.iterrows():
        _status_int = STATUS_MAP.get(_row["Status"], "not_started")
        _remaining = max(0, int(_row.get("Remaining days", 0)))
        _dur = int(_row["duration"])
        if _status_int == "complete":
            _pct, _remaining = 100.0, 0
        elif _status_int == "not_started":
            _pct = 0.0
        else:
            _pct = max(0.0, min(100.0, 100.0 * max(0, _dur - _remaining) / _dur)) if _dur > 0 else 100.0
        _base_row = _baseline[_baseline["task_id"] == _row["task_id"]].iloc[0]
        if _status_int == "complete":
            _a_start, _a_finish = int(_base_row["ES"]), int(_base_row["EF"])
        elif _status_int == "in_progress":
            _a_start, _a_finish = int(_base_row["ES"]), None
        else:
            _a_start, _a_finish = None, None
        _prog_rows.append({
            "task_id": _row["task_id"], "status": _status_int,
            "pct": _pct, "remaining": _remaining,
            "actual_start": _a_start, "actual_finish": _a_finish,
        })
    _upload_prog = pd.DataFrame(_prog_rows)
    fc = pg.forecast(_baseline, _upload_prog, _d)
    alerts, milestones, project_slip = risk_rules.evaluate(
        _baseline, fc, _d, start, **_rule_cfg)


# ── KPIs ──────────────────────────────────────────────────────────────────────
_w = fc["duration"].clip(lower=0)
actual_pct = (_w * fc["pct"]).sum() / _w.sum() if _w.sum() > 0 else 0
planned_pct_val = (_w * fc["planned_pct"]).sum() / _w.sum() if _w.sum() > 0 else 0
base_finish = cpm.workday(start, max(int(fc["base_EF"].max()) - 1, 0))
fc_finish = cpm.workday(start, max(int(fc["f_EF"].max()) - 1, 0))
counts = alerts["priority"].value_counts() if not alerts.empty else pd.Series(dtype=int)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Progress (actual vs planned)", f"{actual_pct:.0f}%",
          f"{actual_pct - planned_pct_val:+.0f} pts vs plan", delta_color="normal")
k2.metric("Forecast finish", nice(fc_finish),
          f"{project_slip:+d} working days" if project_slip else "on baseline",
          delta_color="inverse" if project_slip else "off")
k3.metric("Baseline finish", nice(base_finish))
k4.metric("Alerts: High / Medium / Low",
          f"{counts.get('High', 0)} / {counts.get('Medium', 0)} / {counts.get('Low', 0)}")


# ── Tabs ──────────────────────────────────────────────────────────────────────
_tab_names = ["🚨 Prioritized alerts", "📅 Schedule", "📋 Tasks and progress",
              "🏁 Milestones", "📋 Project charter"]
if not UPLOAD_MODE:
    _tab_names.append("✅ Test results")
_tabs = st.tabs(_tab_names)
t_alerts, t_gantt, t_tasks, t_ms, t_charter = _tabs[:5]
t_tests = _tabs[5] if not UPLOAD_MODE else None

# --- Alerts tab ---
with t_alerts:
    if alerts.empty:
        st.success("No alerts. Every task is on or ahead of plan as of the status date.")
    for i, a in enumerate(alerts.itertuples(), start=1):
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            color = PRIORITY_COLOR[a.priority]
            c1.markdown(f"#### {i}. {a.task}  \n:{color}-background[**{a.priority}**] &nbsp; "
                        f"{' · '.join(f'`{r}`' for r in a.rules.split(', '))}")
            c2.metric("Score", a.score)
            st.write(a.explanation)
            st.caption(f"Slip: {a.slip_days} d · Forecast float: {a.forecast_float} d · "
                       f"Downstream tasks: {a.downstream_tasks} · "
                       f"Milestone slip caused: {a.milestone_slip_days} d")

# --- Gantt tab ---
with t_gantt:
    alerted = set(alerts["task_id"]) if not alerts.empty else set()
    rows, ms_rows = [], []
    order = []
    for r in fc.sort_values(["base_ES", "base_EF"]).itertuples():
        label = f"{r.task_id} {r.name}"
        order.append(label)
        if r.is_milestone:
            ms_rows.append({
                "Task": label,
                "When": ts(start, max(r.f_EF - 1, 0)) + pd.Timedelta(hours=20),
                "Baseline end": ts(start, r.base_EF),
            })
            continue
        cat = ("Has alert" if r.task_id in alerted else
               "Complete" if r.status == "complete" else
               "Critical path" if r.f_float <= 0 else "On track")
        rows.append({"Task": label, "Start": ts(start, r.f_ES),
                     "End": ts(start, r.f_EF), "State": cat,
                     "Baseline end": ts(start, r.base_EF), "Float": r.f_float})
    g = pd.DataFrame(rows)
    mdf = pd.DataFrame(ms_rows)
    fig = px.timeline(
        g, x_start="Start", x_end="End", y="Task", color="State",
        category_orders={"Task": order},
        color_discrete_map={"Has alert": "#d62728", "Critical path": "#ff7f0e",
                            "Complete": "#9e9e9e", "On track": "#1f77b4"},
        hover_data={"Float": True, "Baseline end": "|%b %d"})
    fig.add_trace(go.Scatter(
        x=g["Baseline end"], y=g["Task"], mode="markers",
        marker=dict(symbol="line-ns", size=14, line=dict(width=2, color="black")),
        name="Baseline finish"))
    if not mdf.empty:
        fig.add_trace(go.Scatter(
            x=mdf["When"], y=mdf["Task"], mode="markers",
            marker=dict(symbol="diamond", size=13, color="black"),
            name="Milestone (forecast)"))
    fig.update_yaxes(categoryorder="array", categoryarray=order[::-1], title_text="")
    status_ts = pd.Timestamp(proj["status_date"])
    fig.add_shape(type="line", x0=status_ts, x1=status_ts, y0=0, y1=1, yref="paper",
                  line=dict(dash="dash", color="green"))
    fig.add_annotation(x=status_ts, y=1.02, yref="paper", text="Status date",
                       showarrow=False, font=dict(color="green"))
    fig.update_layout(height=34 * len(order) + 180, legend_title_text="",
                      legend=dict(orientation="h", y=-0.06),
                      margin=dict(l=10, r=10, t=40, b=60))
    st.plotly_chart(fig, width='stretch')
    st.caption("Bars show the forecast schedule from the status date. A black tick marks each "
               "task's baseline finish, so a bar ending to the right of its tick is late.")

# --- Tasks tab ---
with t_tasks:
    tbl = fc.assign(
        **{"Planned %": fc["planned_pct"].round(0), "Actual %": fc["pct"].round(0),
           "Gap (pts)": (fc["planned_pct"] - fc["pct"]).round(0),
           "Baseline finish": fc["base_EF"].apply(lambda d_: cpm.workday(start, max(d_ - 1, 0))),
           "Forecast finish": fc["f_EF"].apply(lambda d_: cpm.workday(start, max(d_ - 1, 0))),
           "Slip (days)": fc["slip"],
           "Forecast float": fc["f_float"].where(fc["status"] != "complete").astype("Int64"),
           "status": fc["status"].str.replace("_", " ").str.capitalize(),
           "Baseline critical": fc["base_critical"]})
    cols = ["task_id", "name", "status", "Planned %", "Actual %", "Gap (pts)",
            "Baseline finish", "Forecast finish", "Slip (days)", "Forecast float",
            "Baseline critical"]
    st.dataframe(
        tbl[cols].rename(columns={"task_id": "ID", "name": "Task", "status": "Status"}),
        hide_index=True, width='stretch', height=38 * len(tbl) + 40)
    st.caption("Critical path (baseline): " + " → ".join(fc[fc["base_critical"]]["task_id"]))

# --- Milestones tab ---
with t_ms:
    m = milestones.rename(columns={
        "milestone": "Milestone", "baseline_date": "Baseline",
        "forecast_date": "Forecast", "slip_days": "Slip (working days)"})
    st.dataframe(m, hide_index=True, width='stretch')
    if project_slip:
        st.error(f"Project end is forecast {project_slip} working days late "
                 f"({nice(fc_finish, year=False)} instead of {nice(base_finish, year=False)}).")
    else:
        st.success("Project end date is holding.")

# --- Charter tab ---
with t_charter:
    if charter_data is not None:
        c = charter_data
        st.subheader(c["name"])
        st.markdown(f"**Objective:** {c['objective']}")
        _c1, _c2 = st.columns(2)
        with _c1:
            st.markdown("**Scope — In**")
            for item in c["scope_in"]:
                st.markdown(f"- {item}")
        with _c2:
            st.markdown("**Scope — Out**")
            for item in c["scope_out"]:
                st.markdown(f"- {item}")
        st.markdown("**Key Milestones**")
        for _m in c["milestones"]:
            st.markdown(f"- {_m}")
        st.markdown(f"**Stakeholders:** {', '.join(c['stakeholders'])}")
        st.markdown("**Top Risks**")
        for _r in c["risks"]:
            st.markdown(f"- {_r}")
        _dl = (
            f"PROJECT CHARTER\n{'=' * 60}\n"
            f"Project: {c['name']}\n\n"
            f"Objective:\n{c['objective']}\n\n"
            "Scope — In:\n" + "\n".join(f"  - {i}" for i in c["scope_in"]) + "\n\n"
            "Scope — Out:\n" + "\n".join(f"  - {i}" for i in c["scope_out"]) + "\n\n"
            "Key Milestones:\n" + "\n".join(f"  - {m_}" for m_ in c["milestones"]) + "\n\n"
            f"Stakeholders: {', '.join(c['stakeholders'])}\n\n"
            "Top Risks:\n" + "\n".join(f"  - {r_}" for r_ in c["risks"]) + "\n"
        )
        st.download_button("⬇ Download charter", _dl,
                           f"{sc['project']}_charter.txt", "text/plain")
    else:
        st.subheader("Project charter")
        st.caption("Fill in the charter for your project. Download as a text file when done.")
        _ch_name = st.text_input("Project name", value=project_title)
        _ch_obj = st.text_area(
            "Objective", placeholder="What will be delivered, by when, and for whom?", height=80)
        _cc1, _cc2 = st.columns(2)
        _ch_scope_in = _cc1.text_area("Scope — in", placeholder="One item per line", height=120)
        _ch_scope_out = _cc2.text_area("Scope — out", placeholder="One item per line", height=120)
        _ch_ms_txt = st.text_area(
            "Key milestones", placeholder="One per line, e.g. Design complete — Nov 19", height=100)
        _ch_sh = st.text_input("Stakeholders", placeholder="Comma-separated names or roles")
        _ch_risks = st.text_area("Top risks", placeholder="One risk per line", height=100)
        _dl = (
            f"PROJECT CHARTER\n{'=' * 60}\n"
            f"Project: {_ch_name}\n\n"
            f"Objective:\n{_ch_obj}\n\n"
            f"Scope — In:\n{_ch_scope_in}\n\n"
            f"Scope — Out:\n{_ch_scope_out}\n\n"
            f"Key Milestones:\n{_ch_ms_txt}\n\n"
            f"Stakeholders: {_ch_sh}\n\n"
            f"Top Risks:\n{_ch_risks}\n"
        )
        _fname = (_ch_name or "charter").replace(" ", "_").lower() + "_charter.txt"
        st.download_button("⬇ Download charter", _dl, _fname, "text/plain")

# --- Test results tab (sample mode only) ---
if t_tests is not None:
    with t_tests:
        res, summary = test_results()
        st.markdown(
            "Each scenario's expected alerts were written down **before** the rules were coded. "
            "This tab compares the system's output against those expectations. "
            "It always uses the **default rule settings** so the 100%/0% targets are stable "
            "regardless of what the sidebar sliders are set to.")
        c_cols = st.columns(len(summary))
        for col, s in zip(c_cols, summary.itertuples()):
            col.metric(f"{s.metric} (target {s.target})", s.result,
                       "met" if s.met else "missed",
                       delta_color="normal" if s.met else "inverse")
        st.dataframe(res, hide_index=True, width='stretch')
