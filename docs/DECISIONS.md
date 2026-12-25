# Decisions
Proposed: narrow stack, local-first, no runtime AI, fixed hosted scenarios. Confirm against existing repository. Record date, decision, alternatives and rationale.

## 2026-12-13 — Strict delivery and finalized priorities

- Accept the owner's authoritative 20-day schedule: Days 1–3 complete, 17 days remain; Day 15 final feature freeze and Day 20 absolute internal release/submission deadline. No buffer or extension. Days 16–20 are for verification, necessary defect fixes, packaging, documentation and release/submission, never new features.
- Supersede the prior freeze, provisional future-day assignments and incomplete P1 item. “Basic automatic project detection” is now explicit. PRODUCT.md records all ten P1 items and eight P2 items; P2 cannot be implemented during the challenge.
- Preserve P0 and the three independent modes. Basic baseline/budget evaluation is P0; cross-branch comparison is P1. Local Docker/offline operation is distinct from P2 centralized deployment. Day 4 is Request Explorer only; reuse Day 3 instrumentation.
- Prefer complete tested workflows. Defer P1 until P0 is reliable and time remains before the freeze. Report feasibility risks immediately and request approval for smaller mandatory implementations or scope reductions; do not trade away security, correctness or usability.
- Archive starter prompt instructions in place with explicit superseded notices, preserving historical text while directing all active work to PLAN.md. Historical entries below remain evidence of prior decisions, not current schedule instructions.
- Continue codex/product-vision-update; the owner authorizes this documentation PR's push and conditional history-preserving merge after successful required checks, no conflicts and normal branch-protection enforcement. No Day 4 implementation or product release is authorized.

## 2026-12-12 — Product vision and integration requirements

Historical snapshot: the schedule/freeze and incomplete-P1 decisions in this section were superseded by the 2026-12-13 decision above.

- Adopt the owner's broader platform vision as proposed requirements, preserving the implemented Day 1–3 baseline and deterministic local-first runtime. This is documentation work, not Day 4 authorization.
- Plan three independent modes rather than requiring an SDK for every workflow. Database-only uses explicitly configured least-privilege PostgreSQL access; API-only measures authorized HTTP workloads without claiming internal SQL attribution; full instrumentation reuses Day 3.
- Promote core CLI, basic API/database modes, performance budgets and a GitHub Actions regression gate into mandatory P0. Retire conflicting earlier optional classifications; retain imports as optional P1 and undated enterprise/cross-language proposals separately.
- Retain current modules rather than build speculative adapters. Document framework, ORM, database, workload, benchmark, collection, analysis, reporting and regression boundaries; add interfaces only for real consumers.
- Separate offline/self-hosted runtime from initial artifact acquisition and optional network-dependent repository integrations. Keep credentials and connectors outside the local analysis requirement.
- Treat five-minute onboarding as a usability target with a recorded measurement protocol, not a verified installation-time claim. Existing Compose and Day 3 privacy controls do not imply one-command project onboarding or comprehensive masking.
- Replace provisional future day assignments with a dependency roadmap. Preserve the AGENTS.md Day 8 freeze pending explicit revision; do not invent a schedule fitting expanded P0 into 20 days. The attachment ends mid-P1 bullet, so record that gap instead of inventing its continuation.

## 2026-12-08 — Day 1 foundation

- Confirmed the repository had no application implementation; retained the starter documents and milestone scope. Local `main` and remote `main` both pointed to `d8204fe`; created `develop` there, then `feature/01-foundation` from `develop`. No push or merge is authorized yet.
- Use React 19 + TypeScript + Vite, FastAPI + SQLAlchemy 2 + psycopg, and PostgreSQL 17. Keep dependencies in npm/uv lockfiles. Avoid a separate API gateway or microservice layer for this slice.
- Interpret the PostgreSQL-only target rule alongside the requested SQLite setup: PostgreSQL owns the demo workload; SQLite owns only local metadata. SQLite is never used as a substitute for PostgreSQL integration verification.
- Serve the production UI from FastAPI on one origin. Native Vite development proxies API calls. This avoids CORS configuration and a second production HTTP server.
- Use Tailwind v4's Vite plugin and the official shadcn Button source, adapted to the existing local class utility and individual Radix Slot package. Reuse semantic tokens and Lucide icons; no chart library until there is real measured data.
- Use a fixed `shop-v1` fixture with integer cent prices, stable IDs and UTC dates. Seed in one PostgreSQL transaction with an advisory lock; preserve recognized fixtures and reject unrecognized nonempty data. A scaling generator belongs to Day 4.
- Readiness probes actual connections and initialized marker rows in both stores. Failures use HTTP 503 with sanitized messages. Liveness is independent of dependencies.
- Keep later navigation pages visible and explicitly unimplemented. No fake metrics, mock traces or inactive controls implying functional benchmark tools.
- Run backend integration tests on `queryflight_test` in a separate test service with temporary storage. Browser happy-path tests use real endpoints; injected failures and empty responses are labeled test fixtures, not application evidence of performance.
- Retain Docker volumes on ordinary shutdown. No automatic reset endpoint or destructive seed operation is exposed. Schema migrations and authenticated hosting are deferred.

## 2026-12-12 — Day 2 static SQL analysis

- Follow the owner's attached Day 2 scope instead of the original tracing prompt. Preserve pending Day 1 merge evidence separately in `79e0a70`; start `feature/day-02-sql-analysis-engine` from verified develop `6bf06e1`.
- Pin SQLGlot 30.40.0 and PostgreSQL dialect; use ASTs rather than regex. Version fingerprints with the SQLGlot version so dependency updates cannot silently masquerade as stable fingerprint identity.
- Keep analysis independent of PostgreSQL and SQLite. Return submitted fragments only to the caller, without storage or logging; this is not a redaction service. No runtime verification or execution-plan claims.
- Use fresh spawned processes, two nonqueued slots and a five-second deadline. A thread timeout alone would leave parser CPU work running; the subprocess permits termination. This is local input containment, not a hosted sandbox or full memory quota.
- Favor conservative rule observations: skip ambiguous WHERE-based Cartesian checks, prove redundant DISTINCT only for scalar aggregate projections, and disclose expression-index caveats. Retain false negatives rather than invent schema/index facts.
- Bundle CodeMirror and PostgreSQL syntax support locally, reusing existing tokens/components. Keep the existing light theme. Cancel/invalidate stale browser responses when editing; retain a server deadline after client cancellation.
- Keep browser workers at two to match the local analyzer capacity. Test overload deterministically in the backend instead of making ordinary UI journeys race for capacity.
- The editor adds a large-bundle build warning (about 782 kB minified / 254 kB gzip for the app bundle). It is a nonblocking local-first tradeoff for this milestone; route-level splitting is a possible later optimization, not a fabricated speed claim.

## 2026-12-12 — Day 3 runtime instrumentation

- Start the requested feature branch from verified local/remote develop `aabbf6129bfe8853535336b2486b141625e5a986`, with a clean working tree. No foundation rebuild or frontend change.
- Use opt-in ASGI middleware and SQLAlchemy engine events with a ContextVar carrying lock-protected mutable request state. Close at final response body to exclude background work; retain immutable completed traces in memory.
- Use monotonic clocks for durations and UTC only for start timestamps. Distinguish cursor execution timing from total request latency; omit an unobserved HTTP status instead of inferring one.
- Reuse the static parser/fingerprint implementation. Runtime sanitization also removes parameter names, quoted identifiers and specialized string literals; declare a separate runtime version namespace. Cache digest keys and sanitized values only, with 128 entries; never cache raw SQL.
- Ignore out-of-context SQL explicitly. Bound active requests, SQL events and completed traces; fail open on collector/parser failures. Suppress neither host nor genuine database exceptions. No queue/exporter/storage service.
- Support verified psycopg sync and async engine paths. Capture source only through bounded opt-in inspection under an explicit application root. No universal ORM/driver claims.
- Keep a separate small read-only local demo rather than adding incomplete tracing UI or modifying existing demo behavior. Benchmark identical fixed SELECT workloads with alternating baseline/instrumented rounds; no CI timing gate.

## 2026-12-13 — Day 4 Request Explorer

- Reuse the existing Day 3 demo factory and collector, mounting the demo in the dashboard process with explicit lifespan management. A separate process cannot share memory; avoid an unnecessary exporter/service or mocked traces.
- Keep the main app uninstrumented and read snapshots outside the collector lock. This excludes recursive Explorer traffic and unrelated dashboard requests without changing Day 3 middleware behavior.
- Return summary-only list pages and one trace's SQL events on detail. Use deterministic start-time/ID ordering and bounded offset pagination; disclose concurrent snapshot shifts rather than claim persistent pagination.
- Define successful retained statistics as completed 2xx/3xx responses; preserve the underlying Day 3 outcome contract and null status. Count/sum only retained recorded SQL and disclose dropped events.
- Reuse CodeMirror for unchanged sanitized text, progressively mounted when expanded; pass only that representation into the existing Analyzer. Relative execution timestamps do not exist, so show ordered duration comparisons instead of a fabricated waterfall.
- Run exactly three fixed local demo HTTP operations from the browser with overlap prevention, timeouts and expected failure messaging. No arbitrary URL executor, polling, persistence, new adapter or dependency.

## 2026-12-13 — Day 5 runtime intelligence

- Start `feature/day-05-runtime-intelligence` from verified local/remote develop `caf5d7f`, preserving the approved Day 4 merge and evidence.
- Analyze only selected completed traces, outside capture/list retrieval. Reuse versioned fingerprints and parser; cap events, structural parses/characters and findings. Return safe partial/unavailable status instead of disrupting trace inspection.
- Treat N+1 as a candidate requiring collection/read ordering plus a narrow relationship-shaped lookup convention. Do not infer parameter diversity, foreign keys or loop intent. Writes, same-table/unrelated-key lookups, failed retries and identifiable initialization/transaction operations are not classified as relationship-loading N+1.
- Combine group repetition/high-cost evidence in one finding; preserve individual slow events as separate measured observations. Document severity separately from confidence and all inclusive heuristic defaults.
- Reference original sanitized SQL by event order instead of duplicating 4 KiB text per group. This retains the existing <500,000-byte detail regression. Do not collect new parameter information, add caches with unbounded lifetimes or create another fingerprint algorithm.
- Add a read-only current trace-ID accessor for exact demo correlation. Compare the same five-order/ten-item ORM result using lazy access versus `selectinload`, and display actual counts from traces, not hardcoded savings. No latency speedup claim.
- Extend existing Explorer/components/tokens with progressive evidence and event navigation. Keep the existing light theme; no dark theme or enterprise adapter was introduced. No mandatory Day 5 scope reduction; Day 15 freeze and 20-day deadline remain unchanged.


## 2026-12-14 — Day 6 estimated PostgreSQL plans

- Keep SQL Analyzer static parsing execution-free. Add a separate, explicit estimated-plan action and endpoint; trace list/detail retrieval never requests plans.
- Restrict the route to one positive-allowlisted SELECT against the managed `public` shop/demo tables. Render SQL only from the parsed AST, bind every ordinary literal, reject unresolved captured placeholders, writes, DDL, CTEs, subqueries, locks, functions and external database selection.
- Use only `EXPLAIN (FORMAT JSON)` with planner costs and no `ANALYZE`; never imply actual work or measured runtime. Preserve unknown plan nodes and nested children; label units and missing evidence throughout.
- Provision a dedicated non-superuser role with explicit five-table `SELECT`, read-only defaults and transactions, explicit search path, bounded timeouts, response/tree limits and nonqueueing concurrency. Keep all SQL and credentials server-side.
- Add 500 fixed plan products and use live PostgreSQL output for UI examples. Do not force planner settings or invent index choices. No scope reduction, new dependencies, runtime AI or Day 7 work. Day 15 freeze and Day 20 deadline remain unchanged.

## 2026-12-16 — Day 7 database-only integration

- Start from merged develop `3c58580`; preserve all existing branch work and use the existing healthy disposable `queryflight-test-db` service for PostgreSQL tests. Use a separate Compose project and distinct ports for the synthetic external-database browser workflow; do not disrupt the existing QueryFlight app/database.
- Keep the operator profile environment-only and fixed at process startup. Browser requests select/activate only its profile name and cannot choose a host, URL, credentials or database. Keep one process-local active connection, bounded pools/slots and disconnect/shutdown cleanup rather than introducing persisted profile management or a multiprocess abstraction.
- Fail closed on database mismatch, PostgreSQL version below 12, administrative role privilege/membership, missing schema usage, schema create permission, table write privilege or missing table SELECT. Require full TLS verification for non-loopback hosts; disable TLS only for literal loopback and the explicit disposable `test-db` service.
- Use fixed parameterized catalog queries and read-only transactions; retrieve metadata on demand, cap relation/detail results and disclose caps. Never query application rows for schema exploration or use `COUNT(*)` for row estimates.
- Reuse the Day 2 SQL AST for small conservative schema observations and the Day 6 external estimated-plan path. Report uncertain scope rather than guessing; require explicit plan authorization; keep `EXPLAIN ANALYZE` and arbitrary functions, views and unsupported SQL rejected.
- Keep the external demo in an optional separate Compose profile. Use a restricted synthetic reader and self-signed local TLS certificate, with the private key volume isolated from the app's read-only CA volume. Initialize with SQL, not an executable host-mounted shell script.
- Verify the shared server-side database lifecycle once per browser run; then resize that workflow to a mobile viewport. Multiple independent UI tests against one process-local connection can race across Playwright workers; do not disguise the skipped duplicate lifecycle as a second pass.
- No mandatory Day 7 requirement was reduced. Do not begin Day 8 until the owner explicitly authorizes it; preserve the Day 15 freeze and Days 16–20 verification/release window.

## 2026-12-18 — Day 8 isolated PostgreSQL schema sandbox

- Use one fixed private Compose PostgreSQL service with a separate volume and dedicated credentials. Never provision Docker resources from the app or accept a client-selected destination. The app and test container join the internal sandbox network; no sandbox PostgreSQL port is published.
- Keep source and target access separate. Source catalog extraction is read-only and catalog-only; sandbox DDL uses a dedicated fixed engine. Verify the fixed service identity before mutations and verify a per-database identity plus the ownership ledger before inspection/deletion.
- Recreate only an explicit strict subset from typed metadata with quoted identifiers. Reject unsupported relations, types, generated/default expressions, constraints, indexes, RLS and triggers; make missing same-schema table dependencies explicit. Do not copy records or weaken omitted constraints silently.
- Use one active sandbox, a four-operation process-local DB concurrency cap, one mutating lifecycle operation, bounded schema/statement/lock/create limits, and Compose/PostgreSQL resource controls. Do not claim a hard disk quota: the volume has none.
- The local PostgreSQL integration test exposed that psycopg SQL composables are not SQLAlchemy `Executable` values and generated UUID strings need an explicit PostgreSQL UUID cast. Fix both boundaries and retain the test. Browser verification also exposed the missing `/lab` SPA fallback; add it and preserve the deliberately collapsed details UI by opening it in the test.
- Keep Day 9 data generation, Day 10 index experiments and Day 11 scale simulation out of Day 8. No mandatory scope reduction. The 20-day deadline, Day 15 feature freeze and Days 16–20 verification/submission window remain unchanged.

## Day 10

Use PostgreSQL transactional B-tree creation and a separate NOLOGIN reader on the verified sandbox. This measures a real planner choice without installing extensions, forcing scans or retaining DDL. Compare medians and report noise explicitly. Keep source plans estimate-only.

## Day 11

Use one confirmed reusable synthetic workspace. Explicit per-table counts avoid accidental scale multiplication. One parent holds the lifecycle permit across all child operations. Compare paired result counts and order-insensitive hash sums outside timed runs, without exporting records. Keep the Day 10 noise threshold and all raw timing samples. Typed placeholders protect literal values in JSON exports.

## Day 12

Promote the already locked HTTPX dependency to runtime. Use the direct asynchronous transport to avoid automatic redirects, cookies, proxy environment and client URL logging. Preserve original Host and TLS identity over a pinned address. Use counted completion windows and nearest-rank samples. Require explicit write confirmation. Keep public IDs separate from private parameters. API-only execution cannot redirect an application's database.

## Day 13 performance gates

Use explicit public workload, dataset, environment and revision labels because qf-http-1 deliberately omits private request configuration. Preserve one report in service memory. Baselines are reviewed portable snapshots, never automatically promoted.

## Day 16 · Local workspace and approval boundary

The owner extended the freeze exception to onboarding and persistence. Keep authority in the existing server and SQLite volume. Compare all IPv4 answers before use and expire changed registrations. Persist only after explicit inspection and confirmation. Require separate confirmation for writes and for 1,000 or more requests counting warm-ups. This conservative threshold leaves the existing 10,000 measured request cap unchanged.

Use browser-native IndexedDB and Web Crypto for reduced workspace artifacts. Do not introduce a password manager or an account service. Reuse the database and collection editors from Connections. Keep explicit exports for portable review and CI. See [security](SECURITY.md).

## Day 17 · Scalable HTTP measurement

Keep the existing one-process job and fixed pool. One million limits attempts including warm-ups. Retain the established 50-worker ceiling and extend the overall deadline to four hours so paced trials can finish. No distributed queue. Exact latency summaries remain available for existing measured counts through 10,000. Use a fixed logarithmic histogram for larger plans and bound interval history to two minutes. Include the aggregation method in regression compatibility. Highlight 429 responses at 5% and count Retry-After presence only. Preserve HTTP and CLI artifact names.

## Day 17 HTTP follow-up

Retain the existing endpoint schema and preview/start boundary. A one-request preset sets zero warm-ups. A reserved body token derives its decimal value from synchronous started counters, with no script execution or retained payload history. Use one reusable HTTP/1.1 transport per worker to avoid shared connection lock contention. Keep the same overall concurrency, TLS verification, address pin, timeouts and no-retry behavior. See [diagnostic controls](../evidence/day-17/HTTP.md).
