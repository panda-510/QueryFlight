# Known issues

Current limits are in [the security guide](SECURITY.md), [integration matrix](../CONTRIBUTING.md#support-matrix) and [hardening findings](../evidence/final-hardening/README.md). The isolated mobile focus failure remains unexplained despite successful repeats. Older entries below retain their original status at the time.

## Milestone history

Current requirements assessment: 2026-12-18. Historical workflow entries are retained below.

## Product update constraints

- Resolved on 2026-12-13: the owner supplied “Basic automatic project detection,” the complete P1/P2 lists and an authoritative daily schedule. Prior unresolved requirements/freeze decisions are superseded by [PLAN.md](PLAN.md).
- Delivery is strictly 20 days total: Days 1–7 merged, 13 days remain including Day 8, final feature freeze on Day 15, and absolute release/submission deadline on Day 20. No extra buffer. Days 16–20 are not feature-development time.
- Feasibility risk: isolated experiments, basic three-mode workflows and CLI/budget/onboarding integration must be reliable before the freeze. Defer P1 first; report risks immediately and seek approval for any smaller mandatory implementation or explicit P0 reduction. Do not extend the deadline or trade away security, correctness or usability.
- Database-only PostgreSQL integration is merged. Day 8 isolated schema recreation is locally implemented and verified; publication/review status is in the evidence log. API-only benchmarking, synthetic data, index/scalability experiments, CLI, budgets and performance gates remain unimplemented. Existing development CI must not be presented as a performance regression gate.
- Five-minute onboarding and one-command existing-project setup are unverified targets. P1 retention/sampling/reports and P2 enterprise integrations remain proposals. Existing runtime masking/collection has the limitations below; basic sensitive-data masking remains P0.
- Days 4–8 were merged. Day 9 merge still requires separate approval.

| Severity / status | Issue | Reproduction / actual behavior | Expected follow-up |
|---|---|---|---|
| Scope / planned | Performance workflow UI is not implemented | Open Scale Lab, Experiments or Baselines: explicit planned-state page | Implement only after milestone approval; static analysis, Day 3 instrumentation and Day 4 Explorer exist; later workflow features remain proposed |
| Review / pending | Codex review availability is unconfirmed | [Review request posted on PR #1](https://github.com/panda-510/QueryFlight/pull/1#issuecomment-7559858934); no acknowledgment or submitted review at this snapshot | Await actual review; repository owner may need to enable the integration; do not infer approval |
| Workflow / limitation | Private-repository branch protection unavailable under current plan | GitHub returned HTTP 403 with an upgrade/public-repository requirement | Keep visibility unchanged; manually require successful configured checks and separate owner approval before merging |
| Low / open | GitHub Actions runtime warnings | Initial successful remote runs warn that checkout v4, setup-node v4, setup-uv v6 and upload-artifact v4 target Node 20 and run under forced Node 24 | Track a future Action version update; all configured jobs currently pass |
| Release / pending | No public release or hosted demo | [PR #1](https://github.com/panda-510/QueryFlight/pull/1) and successful CI exist in the private repository; no release/deployment published | Release/visibility decisions require separate authorization |
| Low / open | Test-client dependency deprecation | Backend tests emit a Starlette warning about `httpx`; tests pass with a deprecation warning | Migrate the test-client dependency when reviewed; no runtime behavior is affected |
| Scope / accepted | Initial schema uses `create_all` | Restart preserves existing tables; it does not migrate schema changes | Add migrations when a later milestone changes persisted schemas |
| Scope / accepted | Single local process, no authentication or hosted quotas | Compose binds to loopback; no public deployment is configured | Add hosting controls before exposing the application publicly |
| Verification / limited | Browser coverage is Chromium only | Desktop 1440×1100 and mobile viewport 390×844 tested | Firefox, WebKit, real mobile devices and full screen-reader audits remain untested |

Resolved during this session: missing project skills were supplied by the user; initial Python formatting issues were fixed; Docker build context now excludes nested virtual environments and databases; redundant shadcn utility packages were removed; ESLint was updated to a supported release; API docs use local assets and work through the Vite proxy. Chromium download timed out once and succeeded on its automatic retry. These are not outstanding application failures.

## Day 2 limitations

- SQLGlot accepts some syntax that PostgreSQL would reject; no schema, type, full lineage, index or execution-plan validation occurs. A bare JOIN without ON is normalized to CROSS by SQLGlot and is conservatively excluded from QF002.
- Static rules can miss patterns. WHERE-based joins, explicit ESCAPE patterns, parameterized patterns/offsets and ambiguous DISTINCT cases are intentionally conservative. Findings are not measured performance results.
- No SQL history is saved. Returned AST/fragments can contain submitted literal values; fingerprints are not an anonymization guarantee. Use synthetic input.
- Two worker slots are per server process, not a distributed quota. The local deployment has no authentication, hosted rate limit or OS memory sandbox. Do not expose this local demo publicly without separate hosting controls.
- Source locations are optional token anchors; SQL fragments can be regenerated/truncated. Fingerprints are version-bound and not proofs of semantic equivalence.
- The local CodeMirror editor increases the app bundle to approximately 782 kB minified / 254 kB gzip, triggering Vite's size advisory. Build succeeds; no performance benchmark is claimed.
- Only Chromium desktop/mobile viewports and the existing light theme were verified. No dark theme exists. Screen-reader, Firefox, WebKit and real-device coverage remain unverified.
- GitHub Codex review must be confirmed from an actual response. The local review is explicitly the same assistant's self-review, not independent external approval.

## Day 3 runtime limitations (historical snapshot, 2026-12-12)

The following describes Day 3 alone; Day 4 adds the Explorer and mounted-demo integration described below.

- Instrumentation is opt-in; the main dashboard and its planned Traces page are unchanged. The separate read-only demo has no trace-export endpoint.
- Only PostgreSQL/psycopg sync and async SQLAlchemy engine paths are verified. No other ORM/driver certification, cross-process context propagation or raw-thread propagation is claimed.
- Requests close at final response body. Background SQL is excluded; in-flight SQL completion after closure is dropped. Outer error handlers can generate a status the middleware never sees, represented by null.
- SQL duration is cursor execution, not total query/transaction/ORM time. Compilation/connection failures may lack a SQL event.
- Bounded sanitization preserves unquoted schema identifiers; it is not general confidential-query anonymization. First-seen statements are parsed synchronously; digest/sanitized-output caching amortizes repeated statements. Optional source capture adds stack-inspection cost.
- Collection is per process and in memory. Custom collector callbacks must remain fast/nonblocking and bounded; fail-open catches ordinary exceptions, not blocking or resource exhaustion. No authentication, public hosting controls, persistence or Request Explorer was added.
- The overhead result is a small warm-cache local experiment, not a performance guarantee; full configuration and actual samples are retained in evidence/day-03-benchmark.json.
- Local review is same-assistant self-review. External Codex review status must be determined from the actual PR response, never inferred.

## Day 4 Explorer limitations

- In-memory, per-process retained data only. Standalone Day 3 processes and multiple workers do not share collectors; supported Compose uses one process and the mounted demo. No external SDK ingestion, persistence or exporter.
- Offset pages are independent snapshots; new traffic/eviction may shift pages. Old trace links return an explicit missing/evicted response. Manual refresh only.
- Only the mounted runtime demo is instrumented. The original shop/dashboard/health/analyzer and retrieval calls are excluded. Source capture remains opt-in and unavailable in the default demo.
- Cursor durations exclude acquisition/fetch/ORM work; sums may overlap. Ordered duration bars are not a waterfall. Unobserved HTTP status remains unknown and dropped SQL is disclosed.
- Sanitization preserves unquoted identifiers; the Analyzer may reject some sanitized representations. Nothing restores literals or executes SQL through the Explorer.
- Chromium desktop/mobile viewports and existing light theme are verified; no dark theme, real-device, full screen-reader or other-browser certification. Clipboard failures provide manual-copy guidance.
- Existing Vite large-bundle advisory and Starlette test-client warning remain nonblocking. No new dependency or timing improvement claim.

## Day 5 runtime intelligence limitations

- N+1 remains a heuristic: first retained collection read, same-namespace naming convention and simple equality lookup are required. No verified FK, loop, parameter equality/diversity or returned-row evidence; intentional independent work and successful retries can look similar. Complex/irregular/composite-key patterns can be missed.
- Post-capture parsing has per-call event/group/character limits, not a hard process deadline. Incomplete/finding-limit/parser-failure states are explicit; no raw fallback or cross-request grouping. Repeated retrieval recomputes the selected trace; there is no persistent cache or list-wide analysis.
- SQL/group timing remains cursor-only and may overlap. Query-count comparison proves equivalent synthetic results with fewer statements, not reduced latency or a universal optimization guarantee. Engine microbenchmark excludes HTTP/DB/capture/UI/serialization and uses prepared synthetic traces.
- Existing per-process/in-memory retention, demo-only capture, opt-in sources, exposed unquoted identifiers, Chromium-only/light-theme verification, Vite size advisory and Starlette test-client deprecation remain. Day 5 itself added no plan transport or persistence; see the Day 6 limitations below.
- Docker registries intermittently returned TLS handshake timeouts during local app builds. Browser verification used the existing runtime base plus current source and locally built UI through a temporary minimal build context/Compose override. No dependency/Dockerfile change was needed. Normal Dockerfile packaging and Compose/browser CI subsequently passed in both push/PR runs at `efaf082` (links in evidence/LOG.md). Default local Compose also starts the current cached-base image without an override; local registry connectivity remains intermittent.
- Local review is same-assistant self-review, not independent approval. External Codex review is unconfirmed unless an actual GitHub response is recorded in the evidence pack.

## Day 6 estimated-plan limitations

- Plans are PostgreSQL estimates for the fixed synthetic schema. Planner cost units and row estimates are not wall-clock measurements or actual output. Actual loops, buffers, spills, result counts, cache behavior and savings are unavailable; node/finding rules are conservative observations, not optimizer advice or guarantees.
- Only a bounded positive SQL subset over five managed `public` tables is accepted. CTEs, subqueries, writes, locks, functions, casts, cross-schema references and unresolved captured placeholders are rejected. No caller chooses a database URL or external target.
- The fixed 500-row `plan_products` fixture and the other seeded tables illustrate planner choices but may select different nodes as PostgreSQL statistics/version/configuration change. The UI never forces planner settings. No performance improvement is claimed.
- The dedicated role uses table-level `SELECT`, read-only transactions, explicit search path, statement/lock timeouts and a bounded non-queueing semaphore. Bootstrap requires a separate local `PLAN_DB_PASSWORD`; privilege testing is restricted to the disposable test database. No migrations beyond the repository's initial-schema `create_all` workflow are provided.
- Local E2E was verified with Chromium on desktop/mobile only; no additional browser or assistive-technology certification is claimed. Existing Vite bundle advisory and Starlette/httpx deprecation warning remain.

## Day 7 database-only limitations

- Day 7's process-local external profile limitations remain; its merge and publication history are recorded in [evidence/LOG.md](../evidence/LOG.md).
- Only one environment-configured PostgreSQL profile is active per app process. State is in memory and does not synchronize across multiple workers or replicas; no authentication or public-hosting controls exist.
- Catalog row estimates may be unavailable or stale when PostgreSQL statistics are missing. QueryFlight does not run `ANALYZE` or scan application tables to fill gaps. It reports bounded metadata caps and limits table pagination to offsets through 10,000.
- Schema observations are deliberately limited; CTEs, subqueries, quoted identifiers, out-of-scope objects, unknown aliases and ambiguous names produce insufficient context. See [index observation limits](DATABASE_INTEGRATION.md#reading-index-observations).
- External plans require a separately configured local development/test profile and explicit opt-in. Only eligible read-only base-table SELECT plans are accepted; they remain estimates and never use `EXPLAIN ANALYZE`.
- The synthetic external fixture uses a self-signed certificate for local Compose testing only. Remote profiles require full TLS verification. Setup time, Firefox/WebKit, real mobile devices, screen-reader behavior and multi-worker deployment were not measured/verified.
- External Codex review is not claimed unless an actual response is observed after PR creation. Local review by the implementing assistant is not independent approval.

## Day 8 sandbox limitations

- One active sandbox lifecycle per manager process. Dashboard authentication and multi-user/multi-process coordination are not implemented; the default Compose app is one local process on loopback.
- The sandbox PostgreSQL service is separate, private and resource-limited, but its persistent volume has no enforced disk quota. Operator storage capacity is not guaranteed.
- The app's sandbox role is a superuser within the isolated sandbox service; credentials are private server configuration. This does not claim hosted tenant isolation. No Docker socket or production/source access is provided to that service.
- Only the subset in [DATABASE_SANDBOX.md](DATABASE_SANDBOX.md) is recreated. Unsupported objects prevent creation; full schema fidelity and source record browsing remain outside scope. Later milestones added synthetic generation, experiments and scaling.
- A failed or interrupted resource with missing/mismatched target identity is not automatically dropped. The API refuses unverified cleanup; the documented owner recovery procedure may require direct local catalog inspection. There is no orphan sweeper.
- The browser database lifecycle runs only once per process-local app workflow. The separate Playwright mobile project is intentionally skipped; the same real workflow resizes to 390×844, checks horizontal overflow and captures the mobile screenshot. Firefox, WebKit, real devices, screen readers and authenticated/public-hosting behavior are unverified.
- Existing Vite chunk-size advisory and Starlette/httpx test-client deprecation warning remain nonblocking. Local external Codex review status is unconfirmed until a GitHub response is observed.

## Day 9 update

Storage observations cannot enforce a hard quota. The worker requires a single process and a trusted Compose volume. Missing measurements block generation. Legacy empty sandboxes need recreation. See [generation details](SYNTHETIC_DATA.md).

## Day 10

One process, one verified dataset and one in-memory job result. No durable history or hard disk quota. Only simple B-tree keys are supported. Cache ordering and sample noise limit inference. The million-row result was inconclusive. Older external demo volumes may lack region_id. See [recovery and limitations](INDEX_EXPERIMENTS.md). The Vite large-chunk advisory remains open.

## Day 11

One latest in-memory simulation, no automatic resume. Keep the page open to follow the job. A confirmed clear permanently removes the previous dataset. Storage preflight is a soft limit. Reproduction requires private re-entry of literals. Hash sums are probabilistic. Small warm-cache samples do not support tail percentiles or production forecasts. See [Scale Lab](SCALABILITY_SIMULATION.md).

## Day 12

One local process, one pending preview, one latest HTTP result. One IP is pinned per exact origin. Rotating IPv4 answer sets can require reauthorization. IPv6 and automatic failover remain unsupported. No automatic redirects, compressed response decoding or credential acquisition. The trusted local boundary does not authenticate other local processes. Query keys may be logged by the target. Loopback HTTPS trust and hostname checks passed with a temporary test certificate. Remote HTTPS interoperability and other application frameworks remain unverified. Vite's existing bundle advisory remains.

## Day 13 performance gates

Public labels require operator verification. Timing varies on shared runners. Trace findings are inferred. Scale comparison covers only the final scale of baseline-only trials. CI requires repository-owner enforcement. External adoption examples require adaptation. See [security and setup](CI_INTEGRATION.md).

## Day 15 freeze

The unconstrained varchar compatibility failure is resolved by 77d66a9. No open material acceptance defect remains in the tested environment. Use a 022 source checkout and private 0600 secrets. A 077 checkout can prevent the non-root container reading copied Python files. Keep ports free or use the documented overrides. Native Linux host-gateway, remote installations and human five-minute onboarding remain unverified. The Vite chunk and Starlette TestClient advisories remain non-blocking. The project was unlicensed at this checkpoint. The owner subsequently approved [Apache 2.0](../LICENSE) for original material. See [acceptance](../evidence/day-15/README.md).

## Day 16 UI boundaries

The Vite Host mismatch was reproduced and corrected. The connection manager now waits for the server generation and offers retry on list failure. Unsaved SQL and manual endpoint URLs clear on reload. Only the server’s latest job can be retrieved by reference. Browser history includes completed runs observed by the UI. Browser storage can be denied, cleared or evicted. Different origins and profiles have separate caches. Avoid concurrent workspace editing in multiple tabs. The browser cannot recover a removed profile, expired authorization or credentials. Native confirmation dialogs use browser styling. No cross-browser or screen-reader certification is claimed.

## Day 17 measurement limits

A saturated client or fixture affects both latency and throughput. Local HTTP/1.1 loopback timing does not characterize TLS or production capacity. Rolling charts omit older intervals, while aggregate counters cover the full run. A server restart terminates active work. The latest job can be replaced and browser storage can be cleared. ETA assumes stable throughput. Retry-After is observed only, without automatic waiting or retries. Export before replacing the latest run. The Vite chunk advisory and Starlette deprecation warning remain.

The ten-worker local million-attempt run included 95 timeouts at a five-second timeout. The fixture counted 999,905 requests. The strict receipt assertion failed. Subsequent [diagnostics](../evidence/day-17/HTTP.md) reproduced client-side lock contention. Worker-local transports passed the original ten-worker workload with zero timeouts. The historical failures lack individual traces. The [four-worker trial](../evidence/day-17/README.md) recorded two timeouts and 999,998 receipts. It also changed the timeout, so it cannot isolate a cause. Both strict receipt checks failed despite all attempts completing.

## Day 18 acceptance boundaries

- Human usability observations are pending. The [checklist](USABILITY_ACCEPTANCE.md) separates task timing, assistance and participant feedback from automation.
- Tests on macOS arm64 used Docker Desktop, prepared dependencies and Chromium. The isolated runtime test did not exercise a cold offline install. External documentation requires network access. Windows and cross-browser acceptance remain unverified.
- A saved grant is subject to revalidation. A captured local demo trace cannot establish external instrumentation. Results represent the last refresh or locally saved measurements. Live jobs remain single-process. Avoid concurrent workspace editing.
- A relative p95 spread notice can appear even when a performance budget passes. Check matching workload, outcome mix, sample size and actual policy. Resource snapshots and synthetic runs cannot predict production capacity.
- The packaged application returns HTML with HTTP 404 on unknown extensionless page navigations. Dotted paths and API, asset and documentation namespaces remain reserved. The Vite development server transforms the same page shell with HTTP 200. Use the packaged build to verify production status codes.

## Pre-release hardening

- Server catalog shape recognition is conservative. A valid default can still be unsupported. Identity sequences are fresh and recognized timestamp and constant defaults are omitted.
- Schema and plan results are snapshots. After a profile change in another tab, refresh the Analyzer. A rejected stale request now clears the old profile and results.
- QueryFlight is a local, single-user tool. Browser QA uses Chromium desktop and mobile emulation. Human acceptance, cross-browser compatibility and a cold offline install are unverified.

## Final hardening observations

See the [release matrix](../evidence/final-hardening/README.md) for verified restrictions. Plan and sandbox users need ordinary tables without inheritance. Quoted runtime groups are scoped to one process. Browser workspace cleanup failures pause saving. Abrupt native termination can leave a temporary CA directory. A mobile budget-focus assertion failed once during concurrent verification, then passed three isolated repeats and two full suites. No cause established. The existing Vite chunk advisory remains open.
