# Day 16 · Workspace verification

The ten routes below were captured in Chromium from the packaged app at http://localhost:8000 with isolated Compose services and the synthetic shop. These are viewport screenshots. The separate database and API tests exercise the longer workflows. Regression budgets live in Baselines. No standalone Settings route exists.

| Page | Desktop 1440 × 1100 | Mobile 390 × 844 | Area checked |
|---|---|---|---|
| Overview | [Desktop](overview-desktop.png) | [Mobile](overview-mobile.png) | Setup links, readiness, demo and recovery |
| SQL Analyzer | [Desktop](analyzer-desktop.png) | [Mobile](analyzer-mobile.png) | CodeMirror, examples, handoff, estimated plan |
| Database | [Desktop](database-desktop.png) | [Mobile](database-mobile.png) | Connection list, retry, profile generation, masked password |
| API Collections | [Desktop](collections-desktop.png) | [Mobile](collections-mobile.png) | Inspect, confirm, revoke, imports and operation selection |
| API Benchmark | [Desktop](benchmarks-desktop.png) | [Mobile](benchmarks-mobile.png) | Validation, active progress, cancellation, retained result and export |
| Performance Lab | [Desktop](lab-desktop.png) | [Mobile](lab-mobile.png) | Source selection, creation, dataset lifecycle and deletion |
| Request Explorer | [Desktop](traces-desktop.png) | [Mobile](traces-mobile.png) | Filters, pagination, sanitized SQL and keyboard inspection |
| Scale Lab | [Desktop](scale-lab-desktop.png) | [Mobile](scale-lab-mobile.png) | Missing sandbox, workload, replacement and cancellation |
| Index Experiments | [Desktop](experiments-desktop.png) | [Mobile](experiments-mobile.png) | Dataset prerequisites, candidate selection and rollback |
| Baselines | [Desktop](baselines-desktop.png) | [Mobile](baselines-mobile.png) | Completed results, import, budget and gate evaluation |

## Reproduction and findings

- Before the fix, Chromium inspection of the disposable independent-api origin returned HTTP 200 on the packaged service and 403 through Vite. Vite's string proxy changed Host. The explicit proxy now preserves Host and leaves Origin untouched. Both returned 200 afterwards. A mismatched Origin still returned 403. No local origin exception was added to the server.
- The PostgreSQL setup list could load before the active generation arrived. An injected 503 exposed competing loads. Wait for a known generation, reject stale lists and retry explicitly. The real TLS fixture also passed profile, metadata, sandbox, source digest and cleanup checks.
- The initial page audit caught nested main landmarks in Performance Lab and Index Experiments, page-scoped dark mode, light CodeMirror, obsolete milestones and unrelated sandbox errors. Checked ten routes for single main, active navigation, default dark surfaces and viewport overflow. Reviewed all screenshots. Native dialogs use browser styling.
- [Storage boundaries](../../docs/UI.md) favor re-entry over serializing user SQL or imports. Tests check both web storage areas and current history state for synthetic private markers. The server remains authoritative for grants, active profiles and run retention.
- [Reproduction commands](../../docs/TESTING.md#day-16-ui-and-integration). The final Compose suite passed 426 tests with three opt-in skips for storage, million-row index and four-scale database measurements. Browser tests passed 57 with one skipped duplicate mobile database lifecycle. That workflow already checks mobile in the shared desktop test. The ten Vite checks passed at 127.0.0.1:5196. Default port 5173 was occupied. Ruff lint and format, ESLint, TypeScript and production build passed. Vite chunk size and Starlette TestClient deprecation remain advisories.
