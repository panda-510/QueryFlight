# Architecture

## Local deployment

```mermaid
flowchart LR
  UI[React and TypeScript] -->|same origin| API[FastAPI on loopback]
  CLI[CLI] --> API
  CLI --> G[Offline file gate]
  API --> M[(SQLite metadata)]
  API --> D[(Demo PostgreSQL)]
  API -->|catalog and optional plan| X[(Restricted source)]
  API -->|private network| S[(Sandbox PostgreSQL)]
  API -->|real traffic| H[Authorized HTTP service]
```

[Compose services](../compose.yaml) run the web UI and management API together. One trusted operator and one server process own active grants, jobs and bounded trace history. SQLite stores local metadata. Static SQL analysis parses without executing. No external AI service participates.

## Request instrumentation and SQL attribution

```mermaid
sequenceDiagram
  participant H as Host FastAPI
  participant C as Request context
  participant E as SQLAlchemy engine
  participant T as Bounded collector
  H->>C: Bind trace ID
  H->>E: Application SQL
  E->>C: Cursor interval and sanitized shape
  H->>T: Complete trace
  H->>C: Reset context on exit
  T-->>H: Read snapshot for detail analysis
```

[The adapter](RUNTIME.md) runs inside the application. Cursor time omits pool wait and result consumption. Repeated fingerprints support investigation without establishing equal values.

## External database trust boundary

```mermaid
flowchart LR
  P[Operator or temporary profile] --> V[Check destination and TLS policy]
  V --> R[Verify role and read-only session]
  R --> C[Bounded catalog reads]
  R --> Q[Eligible SELECT only]
  Q --> E[Optional estimated EXPLAIN]
  E --> F[Sanitized plan]
  C --> A[Allowed structural metadata]
```

Choose verified TLS for external hosts. [Access checks](DATABASE_INTEGRATION.md) constrain a restricted reader. Separating the source keeps generation, index DDL and measured execution off its records, privileges and storage. Planning can still consume resources and take locks.

## Sandbox lifecycle

```mermaid
flowchart TD
  A[Preview supported metadata] --> B[Reserve and record identity]
  B --> C[Create marked private database]
  C --> D[Recreate supported empty structure]
  D --> E[Generate and verify]
  E --> F[Experiments or clear]
  F --> G[Check identity and ownership]
  C -->|partial failure| G
  G -->|verified| H[Delete owned database and record outcome]
  G -->|mismatch| I[Refuse deletion]
```

[Recovery](DATABASE_SANDBOX.md) must respect the ledger and ownership checks. Never replay arbitrary source expressions or remove source defaults.

## Synthetic generation and index trial

```mermaid
flowchart LR
  S[Seed and table counts] --> P[Check resources and dependency order]
  P --> W[Generate batches]
  W --> V[Verify dataset]
  V --> A[Measure original]
  A --> B[Build temporary B-tree]
  B --> C[Measure candidate and check results]
  C --> R[Roll back index and verify cleanup]
```

[Scale Lab](SCALABILITY_SIMULATION.md) repeats measurements at selected sizes and replaces synthetic data with confirmation. The sandbox is disposable. A rolled-back trial does not promote an index into the source.

## HTTP lifecycle

```mermaid
flowchart TD
  I[Manual or imported request] --> A[Authorize origin and validate addresses]
  A --> P[Pin one address and preserve hostname]
  P --> C[Validate workload and require applicable confirmation]
  C --> W[Optional warm-up]
  W --> M[Bounded measured workers]
  M --> R[Summarize outcomes and close transports]
  M -->|cancel| X[Stop work and release resources]
```

[HTTP calls](API_BENCHMARKING.md) reach the actual service, including its own databases, payments and webhooks. A SQL sandbox cannot intercept them. Isolate those dependencies separately. Cancellation cannot undo completed calls.

## Regression and CI

```mermaid
flowchart LR
  B[Reviewed baseline] --> G[Offline compatibility check]
  C[Current observation] --> G
  G -->|comparable| E[Evaluate trusted policy]
  G -->|insufficient or incompatible| I[Exit 6]
  E --> P[Pass or required failure]
  P --> A[GitHub Actions check]
  A --> R[Repository branch rules]
```

[Enforcement](CI_INTEGRATION.md) depends on trusted inputs, evaluator integrity and repository settings. An ordinary workflow cannot protect itself against all changes.

## Historical design notes

These entries describe decisions at each milestone. Current limits and supported integrations are summarized [here](../CONTRIBUTING.md#support-matrix).

Use existing stack if compatible; otherwise React/Vite TypeScript, FastAPI, SQLAlchemy 2, PostgreSQL, SQLite metadata, Docker Compose. Prefer a single web origin (serve built frontend from backend or reverse proxy). Separate demo target app from profiler API logically; avoid unnecessary microservices.
Tracing: ASGI middleware + ContextVar request ID with reset in finally; SQLAlchemy before/after cursor events with monotonic clocks, error cleanup and parameter redaction. Capture bounded query samples and normalized fingerprints. Store request ID, endpoint, duration, status, query count and query durations; never store raw credentials or parameter values.
Analysis: repeated fingerprints within one request are N+1 candidates, not proof; use structured PostgreSQL EXPLAIN JSON for controlled SELECTs. EXPLAIN ANALYZE actually executes queries: use only trusted fixture queries with timeouts.
Simulation: deterministic seeded relational data, disposable dedicated database, bounded sizes and one job at a time. Never allow callers to choose database URLs, shell commands or identifiers; the estimated plan and isolated experiment routes accept bounded SELECT subsets. Resolve index keys against verified metadata. Cleanup on failures. Hosted mode uses fixed smaller quotas, rate limits, no Docker socket, no arbitrary target URLs, no secrets in browser.
Benchmark: warmup, fixed request count/concurrency, identical dataset and workload, monotonic time, report p50/p95, sample count, errors, environment and cache caveats. Compare only compatible baselines. Verify actual index using real measurements; no guarantee of improvement.
API contracts: typed schemas for traces, findings, runs, experiments, baselines and job status. Document actual routes in OpenAPI. SQLite persistence for local metadata; hosted demo may use ephemeral metadata and disclose it.

## Day 1 implementation boundary

The preceding sections define intended architecture, not a list of completed features. This section records the historical Day 1 baseline; Day 2 and Day 3 additions are described below. At Day 1, no tracing middleware, SQL event collection, analysis, jobs, benchmarks or baseline contracts had been added.

| Module | Responsibility |
|---|---|
| `frontend/src/App.tsx` | Responsive console shell, browser routes and explicitly planned milestone pages |
| `frontend/src/pages/overview.tsx` | Real readiness, fixture counts and user-triggered order request |
| `frontend/src/components/` | shadcn Button, shared empty state and text/icon status |
| `frontend/src/index.css` | Semantic tokens, Tailwind v4 and keyboard focus |
| `frontend/src/lib/api.ts` | Typed HTTP contracts, bounded browser timeout and errors |
| `backend/app/main.py` | App factory, engine lifecycle, API composition, sanitized database errors and static frontend |
| `backend/app/config.py`, `database.py` | Server-only settings, password-safe URLs, bounded PostgreSQL pool and sessions |
| `backend/app/demo/` | PostgreSQL shop models, deterministic fixture, response schemas and fixed read routes |
| `backend/app/metadata.py` | Independent SQLite schema and persistent local workspace identity |
| `backend/app/health.py` | Process liveness and readiness of both initialized stores |
| `backend/app/bootstrap.py` | Explicit initialization before the API server starts |

One app container serves the built frontend and API on the same origin. PostgreSQL runs in a separate container; SQLite is an embedded metadata store, never an alternative target for performance experiments. No extra profiler microservice is required. Native development uses Vite's `/api` proxy.

Startup: Compose waits for PostgreSQL → bootstrap acquires a transaction-scoped PostgreSQL advisory lock → creates schema and seeds `shop-v1` atomically → initializes the SQLite workspace → starts Uvicorn. A recognized fixture is retained; unrecognized nonempty tables cause a safe startup failure. Automatic schema migration is not implemented; `create_all` is sufficient only for the initial schema.

Request flow: React fetch → FastAPI route → request-scoped SQLAlchemy session → fixed PostgreSQL SELECT → Pydantic response → dashboard. Orders use eager relationship loading and integer cent totals. No request timing or tracing is recorded. SQLite stores workspace name and initialization timestamp, leaving future trace/run schemas to their milestones.

Routes: `GET /api/health/live`, `/api/health/ready`, `/api/demo/summary`, `/api/demo/products`, `/api/demo/orders`, `/api/demo/orders/{order_id}`. List inputs use `limit=1..100`, `offset=0..1000`; IDs are bounded positive integers. At the Day 1 baseline, no public write, SQL, URL, credential or shell-execution endpoint existed. Day 2 accepts SQL for parsing only. PostgreSQL connection and pool acquisition have 5-second limits; statements have a 3-second timeout. SQLite lock wait is 3 seconds; browser requests time out after 15 seconds.

Compose uses one application process, separate persistent database volumes, a non-root runtime user and loopback-only published ports. The `test` profile has a distinct, disposable PostgreSQL database. Future public hosting requires the quota and isolation controls described above.

## Day 2 static analysis boundary

The owner replaced the original Day 2 tracing scope with static SQL analysis. `app/analysis/` separates contracts, parser, structure extraction, versioned fingerprinting, callable rules, orchestration, bounded subprocess execution and HTTP routing. `POST /api/analysis/sql` has no database dependency and never executes submitted SQL. `/analyzer` uses local CodeMirror assets and typed HTTP results. No analysis is persisted in SQLite. See [SQL_ANALYSIS.md](SQL_ANALYSIS.md) for the full flow, bounds, rule catalog and caveats. EXPLAIN, simulation, general benchmarking, index experiments and rewriting remain unimplemented; the subsequent runtime foundation is described below.

## Day 3 opt-in runtime foundation

`app/instrumentation/` adds pure ASGI request context, engine-scoped removable SQLAlchemy listeners, frozen trace contracts and a bounded in-memory collector. It reuses Day 2 parsing/fingerprints with stricter runtime redaction. The existing dashboard/app remains unchanged; a separate small loopback demo exercises one query, multiple queries and controlled failure. See [RUNTIME.md](RUNTIME.md) for lifecycle, supported configurations, developer integration, timing semantics, bounds and known limitations. Persistent trace history remains unimplemented; the subsequent Day 4 Explorer is described below.

## Future integration boundaries — requirements only

Delivery follows the [strict 20-day roadmap](PLAN.md): Day 15 feature freeze, Days 16–20 verification/packaging/documentation/release only, and Day 20 absolute release/submission deadline. Day 4 is a bounded Request Explorer over the existing Day 3 collector/contracts, not N+1 detection, plan analysis or a new instrumentation layer. Those architecture requirements were finalized in the documentation-only PR #4; the subsequent Day 4 implementation is recorded below.

Priority boundaries follow [PRODUCT.md](PRODUCT.md): the core CLI, basic API/database modes, masking and GitHub Actions budgets/gates are P0. Imports, basic project detection, branch comparisons, HTML/JSON reports, configurable retention/sampling, GitLab and advanced API benchmarking are optional P1. Node.js/Java SDKs, VS Code, additional databases/ORMs, advanced framework detection, enterprise team management and centralized self-hosted deployment are P2, prohibited during this challenge. Local Docker self-hosting/offline operation is distinct from centralized deployment. Preserve future boundaries without adding speculative adapters or dependencies.

Preserve the current module structure and single-origin local application. The three independent modes in [PRODUCT.md](PRODUCT.md) need separate entry paths: explicitly configured PostgreSQL → database analysis; authorized endpoint workload → HTTP benchmark; opt-in Day 3 instrumentation → correlated trace analysis. Database-only and API-only must not depend on installing instrumentation. Laboratory execution, reports and regression evaluation may consume their results as those features are implemented.

These are responsibility boundaries, not new packages or interfaces to create now:

| Boundary | Responsibility and existing starting point |
|---|---|
| Framework adapters | Request lifecycle and normalized routes; reuse Day 3 ASGI middleware. Node.js and Java/Spring Boot remain future proposals. |
| ORM instrumentation adapters | Engine hooks, SQL association and timing; reuse SQLAlchemy listeners rather than replacing them with a speculative registry. |
| Database adapters | Explicit PostgreSQL configuration, capabilities, least privilege, timeouts and controlled plans/experiments; SQLite remains metadata only. |
| Workload providers | Authorized endpoint parameters and controlled SQL scenarios; future importers produce validated workloads, never executable shell commands. |
| Benchmark execution | Bounded requests/concurrency, warmup, monotonic timing, errors, cancellation and cleanup; comparable environment/workload metadata. |
| Trace collection | Reuse bounded immutable contracts and collector; introduce retention/sampling/export interfaces only for implemented consumers. |
| Analysis engines | Reuse static SQL analysis and runtime fingerprints; label static observations, estimated plans and measured evidence distinctly. |
| Report generation | Sanitized, shareable results with units, conditions, limitations and provenance; no credentials or raw sensitive payloads. |
| Regression evaluation | Compatible baselines, configurable budgets and reproducible outcomes; CLI/local operation independent of optional CI connectors. |

Introduce an extension interface only when a real implementation needs it. No empty adapters, speculative abstraction layer, microservice split or current-code refactor is required by this update.

Configuration and authorization belong at mode entry points. Local database connections must be explicit and least-privilege; optimization writes and execution experiments use isolated databases. API workloads default to development/test targets, enforce budgets and require explicit state-changing configuration. Hosted operation continues to use fixed synthetic targets and must not expose arbitrary URLs, SQL, database credentials or production access.

Mask data before collection, persistence, display or export; future configurable retention/sampling must preserve bounds and disclose dropped samples and overhead conditions. Day 3 sanitization is limited and does not establish universal confidentiality. Reports and branch comparisons must carry compatible dataset/workload/environment and version information rather than imply causation from incomparable measurements.

Offline/self-hosted core runtime must be independent of optional network-dependent GitHub/GitLab integrations. Installation may require downloads or preloaded artifacts. Future repository connectors use explicit authorization and isolated credentials; no connector failure should prevent local analysis. Performance merge gates require actual regression evaluation and repository configuration; existing development CI alone is not such a gate.

## Day 4 Request Explorer

`app/explorer.py` provides bounded read-only list/detail projections over the existing collector. `main.py` creates the collector, mounts the existing Day 3 demo at `/api/runtime-demo` and explicitly manages its lifespan; both run in the same process. Explorer/health/assets/analysis are outside instrumentation. The demo retains its own PostgreSQL engine and removable listeners. There is no cross-process transport or persistent trace store.

The React Explorer consumes summaries and selected trace details, generates three predefined local requests, shows ordered cursor-duration bars and hands sanitized SQL to the existing Analyzer. Sorting/filtering/serialization happen outside the collector lock. Source and timing semantics stay compatible with Day 3. See [REQUEST_EXPLORER.md](REQUEST_EXPLORER.md) for contracts, bounds, process limitations and full data flow.

## Day 5 post-capture analysis

`app/runtime_analysis` consumes immutable completed traces on detail retrieval only. It reuses existing versioned fingerprints and the bounded parser, with validated thresholds, conservative structural evidence, deterministic finding contracts and per-call parsing budgets. Group SQL resolves through original event order to avoid duplicate payloads. The collector and instrumentation critical path remain unchanged apart from a read-only active trace-ID accessor for exact demo correlation. `runtime-findings.tsx` and `runtime-comparison.tsx` extend the Explorer; lazy/eager endpoints use the same seeded results with different ORM loading. See [runtime intelligence](RUNTIME_INTELLIGENCE.md) for flow, bounds, privacy and trade-offs.


## Day 6 estimated PostgreSQL plans

`app/plans/eligibility.py`, `database.py`, `parser.py` and `router.py` keep SQL acceptance, least-privilege access, plan acquisition and plan interpretation separate. Only a positive AST allowlist for one bounded `SELECT` over five fixed `public` demo tables reaches `EXPLAIN (FORMAT JSON, COSTS TRUE, VERBOSE FALSE, SETTINGS FALSE)`. The validated AST is rendered to PostgreSQL SQL; literals use psycopg-bound values. `EXPLAIN ANALYZE` is never used. The API exposes no database URL, database selector, schema identifier or arbitrary target.

Trusted bootstrap provisions a non-superuser login, grants `SELECT` only on the five managed tables, fixes `search_path`, and enables default read-only transactions. Plan connections also set connection/read-only options, transaction-level read-only mode, bounded statement/lock timeouts and a pool sized to the configured non-queueing plan semaphore. Input bytes, AST nodes/table references, SQL literal/pagination bounds, JSON bytes, plan nodes/depth and finding count are capped. The endpoint runs only on explicit `POST /api/plans/explain`; request listing, trace detail and static `/api/analysis/sql` never call it.

The parser preserves the PostgreSQL tree, including unknown node types and children, while extracting stable typed fields and conservative observations. All outputs are labeled estimated. Planner cost units are not elapsed time; estimated rows are not actual rows. No loops, buffers, spills, savings or improvement claims are inferred. See [estimated plan workflow](EXECUTION_PLANS.md) for accepted SQL, data, role, redaction, bounds and limitations.

## Day 7 database-only integration

`app/database_integration.py` owns the active PostgreSQL pool for one process. `app/integration/router.py` exposes profile status, explicit verify/connect/disconnect, permitted-schema catalog reads and schema-aware static observations. The active profile holds a server-side `SecretStr`. Only local setup accepts new connection fields. PostgreSQL 12+ roles must be standalone logins with no administrative privilege or role memberships, `USAGE` only on allowlisted schemas and `SELECT` only on their visible relations. Engine pools, operation concurrency, connection/statement/lock timeouts, schemas, pages and detailed metadata are bounded. Transactions are read-only and manager shutdown disposes the active engine.

Fixed parameterized catalog queries return names and metadata only; no application rows or exact full-table counts are read. Details load on demand and disclose when per-object metadata reaches its cap. Schema analysis reuses Day 2's AST and reports insufficient context for ambiguous scopes; it reports narrow B-tree matches and single-column foreign key coverage. External estimated scan guidance uses catalog estimates and root output estimates within the same planning transaction. The Day 6 plan endpoint accepts an external profile only after explicit profile activation and plan authorization, and only for an eligible bounded SELECT on permitted base tables. It uses `EXPLAIN (FORMAT JSON)` without `ANALYZE`, reuses Day 6 validation/sanitization and stays outside tracing and request-list retrieval. See [database-only setup and boundaries](DATABASE_INTEGRATION.md).

The optional `database-demo` Compose profile starts a separate synthetic PostgreSQL fixture with a dedicated reader, a self-signed TLS certificate and separate private-key/public-CA volumes. This is test data only; no production or employer database is configured. The process-local active profile is not shared between multiple application workers, and no credentials or profile are persisted by QueryFlight.

## Day 8 isolated schema sandbox

`app/sandbox.py` owns a fixed `sandbox-db` destination using dedicated service credentials. `app/sandbox_router.py` accepts only source kind, generation, allowlisted schema and bounded table names; it does not accept a destination, SQL, Docker operation or credential. Source catalog work uses the Day 7 configured/managed engine in a read-only transaction. Sandbox administration and experiment-database work use a separate engine factory. The service identity is checked against the fixed control database and role before lifecycle mutations. Each generated database receives an instance-bound identity row; deletion also requires the matching persistent ownership-ledger row and instance token hash.

The catalog extractor reads fixed parameterized `pg_catalog` queries only. It forms an allowlisted structured subset, then emits quoted-identifier DDL from typed metadata. Tables and primary/unique constraints are created in a transaction, followed by ordinary indexes and then supported foreign keys so standalone unique indexes exist before their dependents. Owned serials use new local identities and [recognized default omissions](DATABASE_SANDBOX.md#schema-compatibility-contract) are disclosed. Actual target catalogs are extracted and compared with that representation before the ledger becomes ready; each recreated application table is checked empty. No source records or source DDL are copied or executed. Unsupported objects and dependency gaps prevent creation and appear in a compatibility report.

Compose runs `sandbox-db` as a dedicated PostgreSQL 17 service on an internal network, with separate persistent storage, no published port, bounded CPU/memory/shared buffers/connections and fixed database identity. Per-sandbox caps cover table count, columns per table, total constraints/indexes, structured schema bytes, connections, statements, locks and creation duration. One sandbox lifecycle is active per manager process. PostgreSQL's storage volume has **no hard disk quota**; no capacity guarantee is claimed. See [DATABASE_SANDBOX.md](DATABASE_SANDBOX.md) for exact limits, the recovery boundary and the reproducible real-PostgreSQL workflow.

The Performance Lab explicitly separates source metadata from the disposable experiment database. Day 8 provided schema-only recreation. Subsequent stages use synthetic rows exclusively.

## Day 9 update

The sandbox router delegates to one Jobs instance per application. It shares the manager lifecycle permit and opens only verified private engines. A durable intent precedes the atomic COPY and descriptor transaction. See [generation details](SYNTHETIC_DATA.md).

## Day 10 index experiments

The Experiments page submits a dataset ID and SELECT to app/experiments.py. Its single worker shares the sandbox lifecycle lock with generation. app/index_candidates.py binds the plan allowlist to verified tables and derives B-tree keys. Transaction-local role changes separate measurement from DDL. Rollback precedes independent catalog verification and result publication. See [limits and execution flow](INDEX_EXPERIMENTS.md).

## Day 11 Scale Lab

[Scale Lab](SCALABILITY_SIMULATION.md) delegates to app/simulations.py outside the instrumented demo. A server-held preview binds the workspace, query and limits. A single lifecycle permit spans synchronous Day 9 preparation and generation and Day 10 restricted trials. Standalone paths retain their own locking. The worker publishes verified scales only. Generation markers are durable while the preview and latest report remain process-local.

## Day 12 HTTP benchmarking

Browser and repository CLI submit the same qf-endpoint-1 definition to the management router, outside the instrumented runtime demo. app/http_target.py checks operator and temporary registrations and pins one IPv4 destination. app/benchmarks.py runs bounded asynchronous workers with one reusable HTTPX transport per worker, a shared sandbox lifecycle permit and process-local qf-http-1 snapshots. Only the operator verification script reads Docker fixture counters. No Docker socket enters the service. See [measurement contract](API_BENCHMARKING.md).

## Day 13 performance gates

The browser uses the loopback regression API. The offline CLI and CI import the same pure comparison functions in backend/app/regression.py. Only the trace adapter reads immutable collector details. No sandbox mutation or SQL execution is involved. See [contracts](PERFORMANCE_BUDGETS.md).

## Day 14 local onboarding

The setup router in `app/onboarding.py` shares the local Host, Origin, fetch metadata, action header and body checks with benchmarks. A single setup lock serializes changes, with up to 40 rate-limited setup attempts per minute. A shared lifecycle permit excludes conflicting sandbox and benchmark actions. PostgreSQL requires one IPv4 answer. HTTP inspection validates the entire IPv4 set and proposes one numeric pin. The process retains up to 40 inspection snapshots and compares registered sets before imports and trials. The benchmark preview also captures the set for start-time comparison. Only the pin travels to the HTTP transport. Compose also denies the resolved addresses of the application and both internal PostgreSQL services. Browser profiles use a fixed option set and libpq hostaddr alongside the verified hostname. Selecting a profile disposes the old pool and increments its generation. Metadata and sandbox requests check source generation. The private sandbox destination and ownership checks remain independent.

HTTP authorization binds the exact origin and IP. Resolution and policy are checked again for document retrieval, workload preview and start. Revocation clears pending previews. A disposable parser in `app/import_document.py` receives only document bytes on stdin with a minimal environment. React renders reviewed templates and caches a reduced copy in the local browser. Explicit selection hands one operation to the existing endpoint editor and the same measurement and regression engines. See [setup](EXTERNAL_INTEGRATION.md) and [supported formats](API_IMPORT.md).

## Day 16 workspace lifecycle

FastAPI serves the new /connections and /settings entry points alongside all existing routes. The hub queries database status, registration metadata and the local trace list. It links to the original editors. No separate connection service or remote collector is involved.

The single process restores validated OriginGrant rows through app/grants.py during lifespan startup. Setup serializes grant mutations. Browser approval adds save=true to registration after inspection. Existing callers omitting save retain session semantics. Benchmark validation and remote specification retrieval reuse the same destination checks. The local cache in frontend/src/lib/vault.ts opens before React and hydrates the template library. Saved results flow back through the existing regression validator. See [security and recovery](SECURITY.md).

## Day 17 bounded HTTP measurements

Reuse the process-local benchmark manager, mutation permit, single pinned destination and structured task group. Each worker reuses one HTTP/1.1 connection when possible. Worker transports share a verifying TLS context and close together on termination. This avoids competing for a shared connection lock. The synchronous started counters assign deterministic body ordinals across both phases before dispatch. At most one request per worker provides backpressure. No per-request task list or response archive is created. The rate gate spans both phases. The request timeout covers pool wait and streamed transfer. The overall deadline covers both phases. Cancellation signals the worker group, unwinds response and pool contexts and releases the permit.

Counts maintains full-phase counters, outcome-specific latency summaries and a rolling 120-second series per phase. Large trials replace sorted raw samples with sparse, bounded logarithmic bins. Job snapshots preserve qf-http-1 and add outcome rates, latency summaries, approximation metadata and 429 observations. The regression validator accepts both old and new methods with counts appropriate to each. See [measurement rules](API_BENCHMARKING.md#reading-a-report).
