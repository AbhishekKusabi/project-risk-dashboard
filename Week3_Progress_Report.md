# EM-293 Weekly Progress Report: Phase 3 (Risk Detection and Analysis)
**Abhishek K Kusabi · Advisor: Prof. Sam Liggero · Check-in Dec 5, 2026**

## Completed this week
- **Progress data and recalculation.** Each task now has a status, % complete and remaining days as of a status date (Nov 30, 2026). The engine recalculates forecast dates from the status date and runs a backward pass against the baseline end date. Forecast float can therefore go negative, which shows when a task is pushing the project late.
- **The 5 rule-based alerts** from the proposal:

| Rule | Fires when |
|---|---|
| Schedule delay | An unfinished task is forecast to finish after its baseline date because of its own slip |
| Blocked activity | A task should have started but a predecessor isn't complete |
| Float consumption | A delayed task has used 50% or more of its float and still has some left |
| Critical-path impact | A delayed or blocked task has negative float, so a milestone or the end date moves |
| Progress deviation | Reported % complete is 20 or more points behind planned % complete |

- **Plain-language explanations.** Each alert says what happened, the new date versus the planned date, and what it affects. Example: *"Permit application and approval has 4 working days of work left. It is now forecast to finish Thu Dec 3 instead of Mon Nov 30 (3 working days late). This task is on the critical path. It pushes: Move-in ready by 3 working days."*
- **Priority ranking** on a 0–100 score: float remaining (40 points), downstream tasks affected (30), and milestone slip the task causes (30). High is 60 or more, Medium 30–59, Low below 30. The score is a decision-support aid, not an objective measure of risk.

## Testing (expected results written before the rules were coded)
| # | Scenario | Expected | Result |
|---|---|---|---|
| S1–S2 | Both projects on track | No alerts | No alerts |
| S3 | Non-critical task 1 day late | Delay + float, no slip | Match |
| S4 | Critical task 2 days late | Delay + critical, release +2 days | Match |
| S5 | Late order blocks delivery | Delay/float/progress + blocked | Match |
| S6 | 15% done vs 40% planned | Progress deviation only | Match |
| S7 | Non-critical late start | Delay, Low priority | Match |
| S8 | Three delays at once | Critical task ranked first, release +3 | Match |
| S9 | Permit 3 days late | Move-in +3 days | Match |

**Against the targets:** delay detection 100% (target 90% or more), false alerts 0% (target 15% or less), milestone forecast exact in 9 of 9 scenarios (target within 1 day). All 16 automated tests pass.

## Issues found and fixed
- **Milestone slip credited to the wrong task.** When several tasks were late, every task got credit for the release slip, so a minor docs delay ranked Medium. The fix: each task now gets credit only for the slip it causes itself.
- **A blocking task ranked Low.** A task 7 days late that was blocking another task ranked Low because it still had 7 days of float. The fix: a task that has used half or more of its float now counts as "tight."
- **Design choice.** Alerts go on the task that causes a problem, not on every downstream task it pushes. The downstream effect appears in the explanation instead. This keeps the alert list short and readable.

## Limitations
- The test scenarios were designed by me, so the perfect scores show the rules behave as specified. They don't prove real-world accuracy. The PM review and harder scenarios in Week 5 will test this further.
- Thresholds (50% float, 20 points) are judgment calls I'll ask the PM reviewers about.

## Next week (Phase 4, by Dec 12)
1. Streamlit dashboard: project progress, planned vs actual, critical path, ranked alerts with explanations, milestone forecast. A scenario picker drives the demo.
2. User review with 2–3 project managers on alert clarity and usefulness.
3. Comparison table: this approach vs. how schedule monitoring is done today (MS Project / Primavera P6).

## Question for you
Are the 50% float and 20-point thresholds reasonable, or would you set them differently?
