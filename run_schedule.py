"""Print and save the baseline CPM schedule for both simulated projects.

Usage:  python run_schedule.py
"""
from pathlib import Path
import cpm

ROOT = Path(__file__).resolve().parent
PROJECTS = {
    "software_release": "2026-11-02",  # project start dates (Mondays)
    "office_fitout": "2026-11-09",
}
SHOW = ["task_id", "name", "duration", "ES", "EF", "LS", "LF", "TF", "critical",
        "early_start_date", "early_finish_date"]

for name, start in PROJECTS.items():
    df = cpm.schedule(ROOT / "data" / f"{name}.csv", start)
    out = ROOT / "output" / f"{name}_baseline.csv"
    out.parent.mkdir(exist_ok=True)
    df.drop(columns=["predecessors"]).to_csv(out, index=False)
    finish = df["early_finish_date"].max()
    print(f"\n=== {name} (start {start}) ===")
    print(df[SHOW].to_string(index=False))
    print(f"Duration: {cpm.project_duration(df)} working days | Finish: {finish}")
    print("Critical path:", " -> ".join(cpm.critical_path(df)))
