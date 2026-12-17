# EM-293 Project Delivery Risk Early-Warning System (prototype)

## Status: Phases 2–4 built (CPM engine, risk alerts, dashboard)

**Open the dashboard:**
```
pip install -r requirements.txt
streamlit run app.py       # opens http://localhost:8501 in your browser
```
Pick a scenario in the left sidebar. Tabs: Prioritized alerts · Schedule (Gantt) · Tasks and progress · Milestones · Test results.

**Command-line tools:**
```
python -m pytest -q        # 25 tests, all passing
python run_schedule.py     # baseline schedules for both projects -> output/
python evaluate.py         # run all 9 test scenarios and score the targets
python evaluate.py S8      # see the ranked alerts and explanations for one scenario
```

## How the pieces fit
`data/*.csv` → **cpm.py** (baseline schedule) → **progress.py** (status-date progress + forecast) → **risk_rules.py** (5 rules, explanations, ranking) → **evaluate.py** (scenarios in `scenarios.py` vs expected results)

| Week 3 file | What it is |
|---|---|
| `progress.py` | Progress table (status, % complete, remaining days) and schedule recalculation from the status date |
| `risk_rules.py` | The 5 alert rules, plain-language explanations, priority score |
| `scenarios.py` | 9 test scenarios with the expected alerts written in advance |
| `evaluate.py` | Runs every scenario and measures detection, false alerts, milestone accuracy |
| `tests/test_risk.py` | Week 3 tests |

## Week 2 files
| File | What it is |
|---|---|
| `cpm.py` | Scheduling engine: loads tasks, checks the data, runs forward/backward pass, float, critical path, Mon–Fri dates |
| `data/software_release.csv` | Simulated project 1: 20 tasks, 4 milestones, 48 working days |
| `data/office_fitout.csv` | Simulated project 2: 18 tasks, 3 milestones, 47 working days |
| `data/validation_case*.csv` | Small networks with hand-calculated answer keys (`*_expected.csv`) |
| `tests/test_cpm.py` | Validation tests |
| `run_schedule.py` | Prints and saves the baseline schedules |

## Scheduling assumptions
Finish-to-start links only, no lag · whole working days · Mon–Fri calendar, no holidays · critical = total float 0 · milestones have duration 0 and are dated when their predecessors finish.

## Validation case 1 (hand calculation)
Network: A(3) → B(4), C(2); B → D(5); C → E(3), F(2); D, E → G(4); F, G → H(2)

**Forward pass** (ES = largest EF among predecessors; EF = ES + duration):
A 0–3 · B 3–7 · C 3–5 · D 7–12 · E 5–8 · F 5–7 · G max(12, 8) = 12–16 · H max(7, 16) = 16–18 → **project = 18 days**

**Backward pass** (LF = smallest LS among successors; LS = LF − duration):
H 16–18 · G 12–16 · F LF 16 → 14–16 · E LF 12 → 9–12 · D 7–12 · C LF min(9, 14) = 9 → 7–9 · B 3–7 · A LF min(3, 7) = 3 → 0–3

**Total float** (LS − ES): A 0, B 0, C 4, D 0, E 4, F 9, G 0, H 0 → **critical path A–B–D–G–H**

Validation case 2 checks two edge cases: two parallel critical paths (both must be flagged) and zero-duration milestones.

## Validation result
| Check | Target | Result |
|---|---|---|
| ES/EF/LS/LF/TF on validation cases (65 values) | 100% | 100% |
| Critical-path identification | 100% | 100% |
| Bad input (dependency loop, unknown predecessor) | rejected with clear message | yes |
