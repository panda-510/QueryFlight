# Day 16 · Workspace verification

The twelve routes below were captured in Chromium from the packaged app at http://localhost:8000 with isolated Compose services and the synthetic shop. These are viewport screenshots. The separate database and API tests exercise the longer workflows. Regression budgets live in Baselines. Connections centralizes setup status and Settings provides browser cleanup.

| Page | Desktop 1440 × 1100 | Mobile 390 × 844 | Area checked |
|---|---|---|---|
| Overview | [Desktop](overview-desktop.png) | [Mobile](overview-mobile.png) | Setup links, readiness, demo and recovery |
| Connections | [Desktop](connections-desktop.png) | [Mobile](connections-mobile.png) | Profile, browser grants, templates and trace status |
| Settings | [Desktop](settings-desktop.png) | [Mobile](settings-mobile.png) | Documentation and browser cleanup |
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
- The initial page audit caught nested main landmarks in Performance Lab and Index Experiments, page-scoped dark mode, light CodeMirror, obsolete milestones and unrelated sandbox errors. Checked twelve routes for single main, active navigation, default dark surfaces and viewport overflow. Reviewed all screenshots. Native dialogs use browser styling.
- [Storage boundaries](../../docs/SECURITY.md) separate local approval, browser metadata and runtime secrets. The packaged app initially returned 404 when opening the new routes directly. Registering both paths in the FastAPI frontend allowlist fixed direct loads and reloads. The Vite upload regression waits for the fieldset to enable before setting files.
- The first fresh-browser run passed, but repeating with immediate navigation exposed a lost collection write. The UI now waits for the IndexedDB transaction before displaying the imported library. Baselines, profile saves and observed completed HTTP runs also wait for storage. A regression reloads immediately after import.

## Independent acceptance

Automated Chromium acceptance used a fresh persistent profile, the packaged loopback service and disposable Compose fixtures. No third-party endpoint was contacted. This verifies workflows and does not establish human usability.

1. Started from Overview. Tested and saved a restricted TLS profile for the independent PostgreSQL fixture. Connected and inspected app.orders. No username, fixture password or custom CA appeared when inspecting Web Storage and decrypted workspace records. The browser key was non-extractable.
2. Inspected and explicitly saved the independent-api fixture origin. Imported one GET from its OpenAPI URL, ran four measured requests at concurrency one and created a baseline. This was a functional check, not a performance claim.
3. Reloaded and reopened Chromium using the same fresh profile. Verified the imported operation, request count, saved run, baseline and HTTP 200 preview without a new grant. Restarted the application service, verified preview again, then selected Reconnect. The previous hostname was present with blank username and password.
4. Recreated only the application container and confirmed its ID changed. The volume retained approval. The browser retained its comparison and supplied a completed HTTP artifact successfully after the live job was gone. Revoked the origin, restarted the application and verified no saved entry and HTTP 409 on preview.
5. A separate FastAPI app attached the repository middleware and engine listeners to an independent SQLAlchemy engine using verify-full and the fixture reader. A TestClient GET to /inventory/1 returned HTTP 200 and one matching record. Its process-local collector showed the route template /inventory/{item}, one SQL event and a fingerprint. A synthetic marker supplied in a query parameter and bearer header was absent. Listeners were detached and the pool disposed. The dashboard did not receive external traces.
6. Controlled DNS fixtures covered reordered answers, pinning, changed and protected addresses, policy changes, explicit reapproval, corruption cleanup and revocation. The saved grant test rejected an unconfirmed 999 measured requests plus one warm-up before traffic. No large-volume run was performed.

A backend run overlapping the browser workflow shared the occupied sandbox and produced one failure and ten setup errors. The isolated backend project passed with no sandbox conflicts. [Reproduction commands](../../docs/TESTING.md#day-16-ui-and-integration).

## Local verification after corrections

- Isolated Compose backend suite passed 427 tests with three opt-in skips for storage, million-row indexing and four-scale PostgreSQL measurements.
- Packaged Chromium at localhost:8000 passed 61 tests with one skipped duplicate mobile database lifecycle. The shared database run also exercises mobile layout.
- Vite on 127.0.0.1:5196 passed 14 desktop and mobile checks. Ruff lint and format, ESLint, TypeScript and the production build passed.

Vite reported its chunk advisory and Starlette warned about the TestClient dependency. External review remains unconfirmed. See [draft PR #17](https://github.com/panda-510/QueryFlight/pull/17) for live CI results.
