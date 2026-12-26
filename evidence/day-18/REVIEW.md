# Day 18 independent review record

## Review scope

A separate Codex reviewer with a fresh context performed a read-only static review of the staged Day 18 work against 5239f63 in this workspace. It inspected the UI changes and relevant measurement and regression paths, including security, correctness, benchmark accuracy, architecture, resource handling, privacy and developer experience. The documentation and verification record were still in progress. The reviewer ran the diff whitespace check and did not execute the workloads or sign off on release readiness. The checks below were run by the implementing session. No GitHub reviewer approval or human usability acceptance is claimed.

## Findings and corrections

| Finding | Correction in bf44b57 | Evidence |
|---|---|---|
| Medium. Compare in Baselines could select a different client's newest server result after a second run completed. | Pass the displayed run ID, explicitly select the saved result and disable submission if that result is missing. | The browser delayed a cancellation, let another API client complete a new job and asserted that the original ID remained selected. |
| Low. Completion immediately before cancellation could stop polling before the completed report was saved. | Store completed start or cancel responses through the same history path as polling. | The same test waited for actual completion before allowing the cancel request through. |
| Low. The failure link led to a selector without showing the saved error breakdown. | Show the selected run's success, failure, status and error counts. | The browser selected the oldest of three real failed runs and verified two HTTP 503 responses. |
| An earlier review pass identified a single-request recommendation that could reopen a larger saved configuration. | The link now describes configuration. Only explicit preset selection changes the workload. | Source review of Overview and the existing single-request preset test. |

The [browser regressions](../../frontend/tests/api-benchmark.spec.ts) and [workspace checks](../../frontend/tests/workspace.spec.ts) passed locally. The static review identified no new security, privacy, benchmark arithmetic or resource-management defect in the inspected changes. This finding is bounded by the review scope.

## Fresh review handoff

1. Check out the Day 18 feature head, read AGENTS.md and compare with 5239f63. Day 17 merged at 32470d7 with the same tree as 5239f63. The later route correction has separate regression evidence in [the verification record](README.md#direct-navigation-correction).
2. Trace a saved grant through origin inspection, DNS and TLS revalidation, pinning, confirmation, cancellation and cleanup. Check that a client cannot restore credentials or turn cached metadata into authority. Inspect PostgreSQL restrictions and verify sandbox identity on failure paths.
3. Follow sample counts, warm-ups, cancellation, latency bins, rate limits, connection bounds, outcome classification and gate compatibility through the [Day 17 records](../day-17/HTTP.md). Check that UI guidance matches the underlying units and does not claim causation.
4. Use [test instructions](../../docs/TESTING.md) with separate disposable projects. Verify navigation, missing results, keyboard focus, narrow screens and credential clearing. Compare the installation and offline evidence with the actual release instructions.
5. Report severity, file and line, reproducible impact, proposed verification and any untested area. Distinguish static conclusions from observed execution. Check final CI, both owner approvals and [human acceptance](../../docs/USABILITY_ACCEPTANCE.md) separately before a release decision.
