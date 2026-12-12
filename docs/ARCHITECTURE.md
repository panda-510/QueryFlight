# Architecture
Use existing stack if compatible; otherwise React/Vite TypeScript, FastAPI, SQLAlchemy 2, PostgreSQL, SQLite metadata, Docker Compose. Prefer a single web origin (serve built frontend from backend or reverse proxy). Separate demo target app from profiler API logically; avoid unnecessary microservices.
Tracing: ASGI middleware + ContextVar request ID with reset in finally; SQLAlchemy before/after cursor events with monotonic clocks, error cleanup and parameter redaction. Capture bounded query samples and normalized fingerprints. Store request ID, endpoint, duration, status, query count and query durations; never store raw credentials or parameter values.
Analysis: repeated fingerprints within one request are N+1 candidates, not proof; use structured PostgreSQL EXPLAIN JSON for controlled SELECTs. EXPLAIN ANALYZE actually executes queries: use only trusted fixture queries with timeouts.
Simulation: deterministic seeded relational data, disposable dedicated database, bounded sizes and one job at a time. Never allow public callers to supply database URLs, SQL, shell commands or identifiers. Use fixed allowlisted scenarios and index definitions. Cleanup on failures. Hosted mode uses fixed smaller quotas, rate limits, no Docker socket, no arbitrary target URLs, no secrets in browser.
Benchmark: warmup, fixed request count/concurrency, identical dataset and workload, monotonic time, report p50/p95, sample count, errors, environment and cache caveats. Compare only compatible baselines. Verify actual index using real measurements; no guarantee of improvement.
API contracts: typed schemas for traces, findings, runs, experiments, baselines and job status. Document actual routes in OpenAPI. SQLite persistence for local metadata; hosted demo may use ephemeral metadata and disclose it.

## Day 1 implementation boundary

The preceding sections define the intended architecture across the ten-day plan. This section records the Day 1 baseline; the Day 2 addition is described below. No tracing middleware, SQL event collection, analysis, jobs, benchmarks or baseline contracts have been added prematurely.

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

The owner replaced the original Day 2 tracing scope with static SQL analysis. `app/analysis/` separates contracts, parser, structure extraction, versioned fingerprinting, callable rules, orchestration, bounded subprocess execution and HTTP routing. `POST /api/analysis/sql` has no database dependency and never executes submitted SQL. `/analyzer` uses local CodeMirror assets and typed HTTP results. No analysis is persisted in SQLite. See [SQL_ANALYSIS.md](SQL_ANALYSIS.md) for the full flow, bounds, rule catalog and caveats. Runtime tracing, EXPLAIN, simulation, benchmarks, indexes and rewriting remain unimplemented.

## Day 3 opt-in runtime foundation

`app/instrumentation/` adds pure ASGI request context, engine-scoped removable SQLAlchemy listeners, frozen trace contracts and a bounded in-memory collector. It reuses Day 2 parsing/fingerprints with stricter runtime redaction. The existing dashboard/app remains unchanged; a separate small loopback demo exercises one query, multiple queries and controlled failure. See [RUNTIME.md](RUNTIME.md) for lifecycle, supported configurations, developer integration, timing semantics, bounds and known limitations. No Request Explorer or persistent trace history is implemented.
