# Independent usability acceptance

**Status — awaiting a real tester.** No participant timing, satisfaction score or feedback has been collected. Browser automation is recorded separately in the [Day 18 verification record](../evidence/day-18/README.md).

Invite a developer unfamiliar with QueryFlight. Give them the README, an unused local Compose project, the disposable fixtures and a clean browser profile. Obtain consent for note-taking. Use an anonymous session ID. Do not record credentials, private URLs, payloads or customer data. A facilitator should stop any attempt to target a real deployment. Use small samples only.

Record the commit, OS and architecture, browser, viewport, available memory, cache state and Docker version. Start timing when the participant reads each task. Stop when they show its success condition or abandon it. Separate downloads and build waits from interaction time. Mark assistance, errors, recovery, or abandonment explicitly. Ask what the participant expected and what they would try next before suggesting a route.

| Task | Observable success | Seconds | Outcome, assistance and feedback |
|---|---|---|---|
| Install | Follow the README in a fresh checkout, verify health, restart and open Overview | — | — |
| Choose an integration | Explain which path needs application code, distinguish demo health from external access and find setup help | — | — |
| Connect PostgreSQL | Verify the restricted fixture host, connect, inspect a table, disconnect and explain what remains saved | — | — |
| Import endpoints | Inspect and approve the local test origin, import OpenAPI and Postman, identify unsupported items and configure one operation | — | — |
| Run a benchmark | Preview and start a single GET, then run a small sample, return after navigation, interpret failures versus goodput and export | — | — |
| Understand capture | Compare lazy and eager demo traces, explain the evidence and open sanitized SQL in Analyzer | — | — |
| Test an index | Select an eligible query, prepare synthetic rows, compare plans and timings, verify cleanup and explain uncertainty | — | — |
| Evaluate a budget | Choose the intended result, create a baseline, compare a matching measurement and explain a failed rule | — | — |
| Configure CI | Find the CI guide, export the budget and reproduce a passing and deliberately failing local gate without publishing anything | — | — |
| Clean up | Revoke the test grant, remove the disposable sandbox and clear the test browser workspace | — | — |

Repeat key navigation using only the keyboard and at a narrow viewport. Ask which result was hardest to trust and where the next step was unclear. Record direct quotations only with permission. Report blockers separately from preferences. Reproduce each defect on the tested revision, link the correction and record the retest. Do not infer acceptance from a completed checklist template.
