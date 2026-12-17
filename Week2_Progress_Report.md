# EM-293 Weekly Progress Report: Phase 2 (CPM Scheduling Engine)
**Abhishek K Kusabi · Advisor: Prof. Sam Liggero · Nov 28, 2026**

## Completed
- **Data model:** each task has an ID, name, duration (working days), predecessors and a milestone flag. The engine checks the input and rejects dependency loops, unknown predecessors and milestones with a duration.
- **CPM engine (Python, Pandas, NetworkX):** forward pass (Early Start/Finish), backward pass (Late Start/Finish), total float, critical path, and conversion to Mon–Fri calendar dates.
- **Simulated datasets:** a software release (20 tasks, 4 milestones, 48 working days) and an office fit-out (18 tasks, 3 milestones, 47 working days).
- **Validation:** two hand-calculated networks used as answer keys. The engine matches all 65 expected values and both critical paths (target 100%, result 100%). 10 automated tests pass.

## Issues found and fixed
- A milestone with no successor showed 30 days of float it didn't really have. Fixed it in the data, and added a test that catches this.
- Milestones were dated one working day late. Fixed so a milestone carries the date its predecessor finishes.

## Schedule status
Weeks 2–3 slipped because of the missed Nov 21 check-in and Thanksgiving week. The Dec 19 buffer absorbs the slip, and the plan still ends on Dec 23:
- **By Dec 5:** Phase 3, risk rules, recalculation, alert explanations and ranking.
- **By Dec 12:** Phase 4, Streamlit dashboard and integration, plus the PM user review.
- **By Dec 19:** Phase 5, testing against the 8 scenarios, final report and presentation.

## Next steps (this week)
1. Add progress data (status date, % complete, actual start/finish) and recalculate the schedule from the status date.
2. Build the 5 alert rules with plain-language explanations and a priority score.
3. Contact 2–3 project managers for the Week 4 review.

## Question for you
Is it acceptable to run the PM review during the Dec 12 week, since that's the first point the dashboard will exist?
