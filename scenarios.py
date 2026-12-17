"""
scenarios.py - Controlled test scenarios with EXPECTED results written before the rules were coded.

Status date for every scenario: Monday, Nov 30, 2026.
  - Software release started Nov 2  -> status day 20
  - Office fit-out started Nov 9    -> status day 15

Every scenario starts from "everything exactly on plan" and then injects specific deviations.
A progress override can set:
  status     - "complete", "in_progress" or "not_started"
  pct        - reported % complete
  remaining  - working days the team says are left (from the status date)
  actual_start / actual_finish - day numbers

`expected` lists the tasks that SHOULD raise an alert and which rules should fire (the ground truth).
Rule codes:
  DELAY   = schedule delay           BLOCKED  = blocked activity
  FLOAT   = float consumption        CRITICAL = critical-path impact
  PROGRESS = progress deviation
"""

PROJECTS = {
    "software_release": {"start": "2026-11-02", "status_date": "2026-11-30"},
    "office_fitout": {"start": "2026-11-09", "status_date": "2026-11-30"},
}

SCENARIOS = [
    {
        "id": "S1", "project": "software_release",
        "title": "Everything on track (software)",
        "overrides": {},
        "expected": {}, "expected_project_slip": 0,
        "why": "No deviations, so any alert is a false alert.",
    },
    {
        "id": "S2", "project": "office_fitout",
        "title": "Everything on track (office)",
        "overrides": {},
        "expected": {}, "expected_project_slip": 0,
        "why": "No deviations, so any alert is a false alert.",
    },
    {
        "id": "S3", "project": "software_release",
        "title": "Non-critical task 1 day late, within float",
        "overrides": {"T08": {"pct": 30, "remaining": 7}},  # plan: 6 days left
        "expected": {"T08": {"DELAY", "FLOAT"}}, "expected_project_slip": 0,
        "why": "T08 has 2 days of float. A 1-day slip uses 50% of it, but the project end is safe.",
    },
    {
        "id": "S4", "project": "software_release",
        "title": "Critical task 2 days late",
        "overrides": {"T09": {"pct": 20, "remaining": 10}},  # plan: 8 days left
        "expected": {"T09": {"DELAY", "CRITICAL"}}, "expected_project_slip": 2,
        "why": "T09 is on the critical path with 0 float, so 2 days late moves the release 2 days.",
    },
    {
        "id": "S5", "project": "office_fitout",
        "title": "Late furniture order blocks delivery",
        "overrides": {
            "F06": {"status": "in_progress", "actual_start": 8, "pct": 50, "remaining": 2},
            "F07": {"status": "not_started"},
        },
        "expected": {"F06": {"DELAY", "FLOAT", "PROGRESS"}, "F07": {"BLOCKED"}},
        "expected_project_slip": 0,
        "why": "F06 should have finished on day 10 and is half done, so F07 can't start. "
               "F06 slips 7 of its 14 float days, so the move-in date is safe.",
    },
    {
        "id": "S6", "project": "software_release",
        "title": "Progress behind plan, team still says on time",
        "overrides": {"T08": {"pct": 15, "remaining": 6}},  # plan: 40% done
        "expected": {"T08": {"PROGRESS"}}, "expected_project_slip": 0,
        "why": "Dates haven't moved yet, but 15% vs 40% planned is an early warning.",
    },
    {
        "id": "S7", "project": "software_release",
        "title": "Non-critical task hasn't started (late start)",
        "overrides": {"T16": {"status": "not_started"}},
        "expected": {"T16": {"DELAY"}}, "expected_project_slip": 0,
        "why": "T16 should have started on day 18. It now slips 2 days, using 2 of 19 float days (low).",
    },
    {
        "id": "S8", "project": "software_release",
        "title": "Several delays at once",
        "overrides": {
            "T09": {"pct": 20, "remaining": 11},
            "T08": {"pct": 30, "remaining": 7},
            "T16": {"status": "not_started"},
        },
        "expected": {"T09": {"DELAY", "CRITICAL"}, "T08": {"DELAY", "FLOAT"}, "T16": {"DELAY"}},
        "expected_project_slip": 3,
        "why": "The critical T09 slip (3 days) drives the end date. The other two stay within float.",
    },
    {
        "id": "S9", "project": "office_fitout",
        "title": "Permit approval 3 days late (critical)",
        "overrides": {"F05": {"pct": 70, "remaining": 4}},  # plan: 1 day left
        "expected": {"F05": {"DELAY", "CRITICAL"}}, "expected_project_slip": 3,
        "why": "Permits are on the critical path, so move-in slips 3 days. 70% vs 87.5% planned "
               "is under the 20-point threshold, so no progress alert.",
    },
]

CHARTERS = {
    "software_release": {
        "name": "Software Release v2.0",
        "objective": (
            "Deliver a fully tested web application—new frontend, backend API, and UAT sign-off—"
            "by Jan 6, 2027."
        ),
        "scope_in": [
            "UX wireframes and final UI design",
            "Backend API development and database schema",
            "Frontend development and frontend–backend integration",
            "System testing, bug fixing, and user acceptance testing",
            "User documentation and production deployment",
        ],
        "scope_out": [
            "Mobile app",
            "Third-party API integrations",
            "Data migration from legacy system",
        ],
        "milestones": [
            "Project kickoff — Nov 2, 2026",
            "Design complete — Nov 19, 2026",
            "Go/No-Go decision — Dec 30, 2026",
            "Release complete — Jan 6, 2027",
        ],
        "stakeholders": ["Product Manager", "Engineering Lead", "QA Lead", "Business Sponsor"],
        "risks": [
            "Frontend development depends on Design complete; design slips cascade to testing.",
            "Testing window (system test + UAT) is compressed if development runs late.",
            "Backend API and frontend are parallel tracks; delays in either block integration.",
        ],
    },
    "office_fitout": {
        "name": "Office Fit-Out — New Location",
        "objective": (
            "Complete construction, furniture installation, and IT setup so the office is "
            "move-in ready by Jan 7, 2027."
        ),
        "scope_in": [
            "Demolition and structural changes",
            "Electrical rough-in and HVAC modifications",
            "Partition walls, painting, and flooring",
            "Furniture order, delivery, and installation",
            "IT cabling and equipment setup",
            "Final inspection",
        ],
        "scope_out": [
            "Building facade",
            "Parking lot",
            "Exterior signage",
            "Kitchen appliances",
        ],
        "milestones": [
            "Contract signed — Nov 9, 2026",
            "Design approval — Nov 14, 2026",
            "Move-in ready — Jan 7, 2027",
        ],
        "stakeholders": [
            "Facilities Manager", "General Contractor", "IT Manager", "Office Administrator"
        ],
        "risks": [
            "Permit approval is on the critical path; any delay moves the move-in date day-for-day.",
            "Furniture lead time is 15 working days with no float; a late order blocks installation.",
            "HVAC and electrical run in parallel after demolition; both must finish before finishing work.",
        ],
    },
}
