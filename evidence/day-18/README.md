# Day 18 integration and usability verification

Implementation bf44b57 on top of Day 17 head 5239f63. [Independent review](REVIEW.md) · [Engineering case studies](CASE_STUDIES.md) · [Human test protocol](../../docs/USABILITY_ACCEPTANCE.md) · [Reproduce](../../docs/TESTING.md#day-18-verification)

## Installation and resource observations

- macOS 27.0.1 arm64 with Docker Desktop and available dependency caches. A clean local Git clone without hard links used a separate Compose project, free loopback ports 8048 and 5478, newly generated private setup values and new volumes. PostgreSQL and SQLite readiness passed before and after app restart. One other database session was present when sampled after restart. The project was shut down. This was a clean source and volume test with cached images.
- A separate clean source export used loopback port 8018, the database-demo and api-demo services and an existing private test configuration. Five services reached healthy state. The backend suite used its own project. No test targeted public services.
- Prepared offline startup used a local runtime image and PostgreSQL image with builds and pulls disabled. Docker confirmed that both attached networks were internal. In-container checks returned HTTP 200 for the HTML shell, readiness, five demo orders, eager demo trace and a nonempty trace list. This covers prepared runtime only. The human documentation links require online access.
- A post-smoke Docker stats sample showed 92 MiB and 0.16% CPU for the app, 28.4 MiB and 0.03% for the demo database and 20.2 MiB and 0.04% for sandbox PostgreSQL. The sandbox memory ceiling was 768 MiB. Its filesystem reported 421 GiB available. These are point observations on the Docker VM, not peak requirements or a dedicated storage allocation.

## Test results

| Scope | Observed result |
|---|---|
| Backend and security | 441 passed, zero skipped with all three optional PostgreSQL checkpoints. The first attempt at 3,072 MiB stopped at the combined scale storage guard with 440 passes and one failure. The documented 4,096 MiB budget passed with the free-space reserve intact. |
| Browser | 67 passed and one skipped on packaged Chromium. The mobile project skips the shared database-only lifecycle by design. The desktop test resizes to mobile and verifies the same workflow and source digest. Vite workspace tests passed 16 across both viewport profiles. |
| Tooling | Ruff lint and format passed for 80 files. ESLint, TypeScript and production build passed. The 951.55 kB minified bundle advisory and Starlette TestClient deprecation warning remain. |
| CLI | Readiness, SQL analysis, configuration validation, authentication, export, deadline, cancellation, SIGINT, reuse and exit statuses 0, 2, 3, 4 and 130 verified. |
| API and database | Automated tests covered OpenAPI, Swagger and Postman parsing, manual configuration, saved approval expiry, revocation and origin checks, TLS and DNS pinning, CRUD, read-only inspection, static SQL, estimated plans, synthetic generation, sandbox rollback and lifecycle recovery. |
| Full instrumentation | Compared matching five-order responses and actual cursor counts. Synthetic fixtures do not establish another application's performance. |

The local HTTP gate [passed](gates/healthy.md), [failed on 100% errors](gates/regressed.md) and [passed after correction](gates/corrected.md). The SQL gate observed [two queries](gates/sql-healthy.md), [six queries and a potential N+1 finding](gates/sql-regressed.md), then [two queries again](gates/sql-corrected.md). Both deliberately degraded controls returned exit 5.

## Workflow and visual review

Reviewed 12 routes in desktop and mobile Chromium using shared tokens and the existing shell. The route sweep checked active navigation, headings, dark surfaces, theme switching and horizontal overflow. Keyboard focus, empty, loading, retry and disabled states were exercised in workflow tests. No independent accessibility certification or cross-browser claim is made.

| Routes | Observed behavior |
|---|---|
| Overview, Connections, Settings | Profile, grants and capture are separate. Expired approvals and unavailable status have recovery paths. The guide and workspace controls remain available. |
| Collections, API Benchmark | Origin inspection precedes imports. Private fields clear. Navigation rejoins active work. Failures show status, outcome and next checks. |
| Database, Analyzer, Traces | Restricted profile and estimated plan context are explicit. Sanitized trace SQL goes to static analysis. Runtime suggestions retain confidence, observed counts and caveats. |
| Performance Lab, Experiments, Scale Lab | Dataset and sandbox prerequisites are visible. The experiment report shows baseline and candidate samples, plan use and timing caveats. Multi-scale controls keep synthetic data separate. |
| Baselines | History selects a specific run, including a late completion after cancellation. The failed gate links to budget export and CI instructions. Missing stored results require a new selection. |

[Overview on desktop](ui/overview-desktop.png) · [Overview on mobile](ui/overview-mobile.png) · [Recent results on desktop](ui/recent-desktop.png) · [Recent results on mobile](ui/recent-mobile.png) · [HTTP errors](ui/http-errors.png)

The populated screenshots use five actual fixture 503s and a deliberately failing two-query cap on a six-query lazy trace. The recorded goodput was zero. A browser check followed the stored failed gate to its comparison, verified the CI guide destination and opened the budget section. The stale-approval and unavailable-service regression uses controlled responses. Human acceptance is pending.

## Repeated million-request control

Ten workers, a five-second request timeout, no pacing, no warm-ups and no retries. The independent local fixture counted exactly 1,000,000 HTTP 200 requests. Zero failures. Measured duration 259.209 seconds and goodput 3857.896/s. Approximate p95 2.992 ms and p99 5.866 ms. Peak client RSS 73.80 MiB and process CPU 90.84% of one logical core. Maximum sampled snapshot 40,880 bytes. All ten connections closed, zero worker tasks remained and the lifecycle permit was released.

[Benchmark export](loopback/http-1000000.json) · [Receiver and resources](loopback/resources-1000000.json). The CLI created and validated a baseline. The native engine used a two-byte response on macOS loopback alongside other development activity. Do not extrapolate this rate to another application. See the [original trials and contention correction](../day-17/HTTP.md).

## Direct navigation correction

After [Day 17](https://github.com/panda-510/QueryFlight/pull/18) merged at 32470d7, its tree matched 5239f63, the common ancestor of [Day 18](https://github.com/panda-510/QueryFlight/pull/19) and develop. The initial reproduction returned JSON with HTTP 404 for a direct HTML request to /missing/nested despite an installed React shell. The React wildcard already rendered a return link during client navigation.

Commit 50e4f45 serves only the installed index with HTTP 404 for unmatched extensionless HTML document GET requests outside reserved namespaces. Matched errors keep their response headers. API, asset and method errors bypass the shell. Vite restricts its fallback to page navigation and returns HTTP 200 for the development shell. The backend owns the packaged status code.

- A staged-tree export built and reached readiness in Docker. Packaged Chromium passed 71 tests with one duplicate mobile database lifecycle skipped because the shared workflow already switches to a mobile viewport. The Vite workspace and navigation suites passed 20. Both exercised direct navigation, reload, keyboard recovery, browser history, API errors, missing assets and method handling. [Packaged desktop](ui/not-found-desktop.png) · [Packaged mobile](ui/not-found-mobile.png)
- Docker pytest passed all 442 tests including security coverage and all three opt-in PostgreSQL cases with a 4,096 MiB dataset allowance. Ruff lint and formatting, ESLint, TypeScript and production build passed. The Starlette test client deprecation and Vite chunk warning remain.
- CLI smoke checks covered exits 0, 2, 3, 4 and 130. The HTTP gate rejected the 100% error control and the SQL gate rejected six queries with one N+1 finding, both with exit 5. Healthy and corrected controls passed with exit 0. The two-query correction returned equivalent five-order results. The million-request evidence above predates this routing correction.
