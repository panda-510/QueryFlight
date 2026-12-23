# QueryFlight
Test your backend at tomorrow’s scale, today.
Local-first API and SQL performance laboratory for FastAPI, SQLAlchemy and PostgreSQL.
Implemented: React dashboard, FastAPI API, PostgreSQL synthetic shop, SQLite local metadata, static PostgreSQL SQL Analyzer, opt-in runtime instrumentation and Request Explorer, runtime findings with a real lazy/eager ORM comparison, explicit PostgreSQL estimated plans, Day 7 database-only integration, and the Day 8 isolated schema-only sandbox. The Performance Lab recreates a supported structure in a separate PostgreSQL service and verifies it without copying source records. [Synthetic data generation](docs/SYNTHETIC_DATA.md) runs inside that sandbox. [Index experiments](docs/INDEX_EXPERIMENTS.md) compare measured sandbox plans and verify rollback. [Scale Lab](docs/SCALABILITY_SIMULATION.md) measures the same SQL workload across synthetic dataset sizes. See [product vision and integration modes](docs/PRODUCT.md), [estimated plans](docs/EXECUTION_PLANS.md), [sandbox setup and safety](docs/DATABASE_SANDBOX.md) and [the revised roadmap](docs/PLAN.md).

The long-term goal is minimal-effort integration into existing projects through independent database-only, API-only and full instrumentation modes. Cross-language SDKs and a five-minute onboarding target are requirements, not verified capabilities. Core runtime stays local-first and independent of runtime AI; optional hosted CI integrations require network access.

## Try your own application

After [setup](#setup), open Overview. Use a trusted local machine and authorized development systems only.

- [Connect database](docs/EXTERNAL_INTEGRATION.md) to test a restricted PostgreSQL login, inspect metadata and create a separate synthetic sandbox. Try [index experiments](docs/INDEX_EXPERIMENTS.md) and [Scale Lab](docs/SCALABILITY_SIMULATION.md).
- [Import APIs](docs/API_IMPORT.md) to authorize a test origin, load OpenAPI or Postman, configure authentication and measure p95 and p99. Requests reach the application and can change its real data. Use the [example files](examples/integration/) and [measured comparison](evidence/day-14-import.json) to practice [performance budgets](docs/PERFORMANCE_BUDGETS.md) and [CI](docs/CI_INTEGRATION.md).
- [Report issues](https://github.com/panda-510/QueryFlight/issues) with a synthetic reproducer and versions. Remove private data first. Contributors should follow [Git workflow](docs/GIT.md) and [testing guidance](docs/TESTING.md).

## Delivery status

Days 1–13 are merged. Day 14 adds [browser onboarding](docs/EXTERNAL_INTEGRATION.md). Day 13 added [performance budgets](docs/PERFORMANCE_BUDGETS.md) and [GitHub Actions checks](docs/CI_INTEGRATION.md) to [API Benchmark](docs/API_BENCHMARKING.md) and the [service-backed CLI](docs/CLI.md). Day 15 is the final feature freeze; Days 16–20 are reserved for verification, packaging, documentation and release/submission. Day 20 is the absolute internal deadline, with no extension or extra buffer. See the [authoritative roadmap](docs/PLAN.md) and [mandatory P0, optional P1 and post-hackathon P2 scope](docs/PRODUCT.md). P1 requires reliable P0 and time before the freeze; P2 is excluded from this challenge.

## Setup
Requires Docker Engine / Docker Desktop with Docker Compose v2 or newer. The first build needs internet access to download dependencies and images. No external service account or AI API key is required.

```sh
cp .env.example .env
# Set POSTGRES_PASSWORD, PLAN_DB_PASSWORD, SANDBOX_ADMIN_PASSWORD and
# SANDBOX_INSTANCE_TOKEN to independent random local values.
docker compose up --build --wait --wait-timeout 180
```

Open [QueryFlight](http://127.0.0.1:8000) and choose **Run demo request**. The response comes from the local PostgreSQL database. [API documentation](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) describe the implemented endpoints.

Open [Performance Lab](http://127.0.0.1:8000/lab) to preview and recreate a supported source schema in the private disposable PostgreSQL service. Generate synthetic rows explicitly after verifying the empty schema. Review [sandbox setup and ownership/safety rules](docs/DATABASE_SANDBOX.md) before using custom external profiles.

```sh
curl --fail http://127.0.0.1:8000/api/health/live
curl --fail http://127.0.0.1:8000/api/health/ready
curl --fail 'http://127.0.0.1:8000/api/demo/orders?limit=5'
docker compose down
```

Startup initializes a fixed `shop-v1` dataset: 12 shop products, 8 synthetic customers, 16 orders, 32 line items and 500 plan-analysis products. Repeated startup preserves it. A restricted PostgreSQL role receives read-only access only to the managed demo tables. PostgreSQL and SQLite use separate named volumes. `docker compose down` preserves data; **`docker compose down --volumes` deletes this project's local demo and metadata**. Never use a production database.

Environment variables are documented in [.env.example](.env.example). Compose fixes the container database host/port to `db:5432`; `POSTGRES_HOST` and `POSTGRES_PORT` select the native development connection. `APP_PORT` changes the loopback web port (default 8000). The PostgreSQL development port is loopback-only (default 5433). `METADATA_PATH` applies to native development; Compose stores SQLite at `/data/metadata.db`. No environment secrets are compiled into the frontend.

### Native development

Requires Node.js 24, npm, uv and Python 3.12 (uv can install it).

```sh
docker compose up -d --wait db
cd backend
uv sync --frozen --python 3.12
uv run --frozen python -m app.bootstrap
uv run --frozen uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the Vite URL printed by the command. Vite proxies `/api` to port 8000. To serve the production UI from FastAPI, run `npm run build` in `frontend` before starting the backend. The native commands assume the default API/database ports. If you change them, also update the Vite proxy and `PLAYWRIGHT_BASE_URL` as appropriate.

### Verification

```sh
# Complete backend suite against a separate, disposable PostgreSQL database:
docker compose --profile test run --build --rm test

# From backend/:
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest -q  # Unit tests; PostgreSQL tests explicitly skip here.

# From frontend/:
npm ci
npm run lint
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e  # Requires the Compose app on port 8000.
```

Integration tests require `RUN_POSTGRES_TESTS=1` and `POSTGRES_DB=queryflight_test`; they recreate that test database's application tables. The Compose test profile provides an isolated PostgreSQL service with temporary storage and never shares the demo volume. Stop the test database when finished with `docker compose --profile test stop test-db`.

See [architecture](docs/ARCHITECTURE.md), [verification strategy](docs/TESTING.md), [progress](docs/PROGRESS.md) and [known limitations](docs/KNOWN_ISSUES.md).

### Troubleshooting

- Docker must be running. Check `docker compose ps` and `docker compose logs app` if readiness fails.
- A changed password in `.env` does not change a password already stored in a PostgreSQL volume. Restore the original local value, or delete only disposable demo volumes after accepting data loss.
- If ports are occupied, change `APP_PORT` / `POSTGRES_PORT` in `.env`.
- Initialization refuses nonempty data without a recognized fixture marker. Use a dedicated empty demo database; do not point the app at another database.
- `/api/health/live` checks the process; `/api/health/ready` returns HTTP 503 when either database or its initialization marker is unavailable.

## Evidence
See [evidence/README.md](evidence/README.md) and [evidence/LOG.md](evidence/LOG.md). Local verification is recorded separately from GitHub Actions and public release status.

## Safety
Never connect experiments to production databases. Hosted demo must use bounded synthetic fixtures.
Day 1 binds both published services to loopback and exposes only fixed read endpoints. It has no authentication or hosted quotas and is not a public deployment. Prices are integer cents; displayed row counts and orders are actual database results, not performance measurements.

## Day 2: SQL Analyzer

Open [the local SQL Analyzer](http://localhost:8000/analyzer) after starting Compose. Analyze one synthetic PostgreSQL statement to inspect its AST, tables/columns/joins, clauses, versioned fingerprint and seven deterministic static rules. SQL is parsed only: no execution, persistence, runtime AI, EXPLAIN or performance measurements. See [the analysis contract and limitations](docs/SQL_ANALYSIS.md). Opt-in runtime instrumentation is separate, as described below.

## Day 3: runtime instrumentation foundation

An opt-in ASGI/SQLAlchemy module now associates local HTTP requests with real PostgreSQL cursor operations. The existing dashboard is unchanged. See [runtime integration, demo commands and limitations](docs/RUNTIME.md). Collection is bounded and in memory, parameters/literals are sanitized, and completed requests exclude later background SQL. The separate local example exercises healthy, multiple-query and controlled-failure endpoints. No Request Explorer or persistent trace history is included.

## Day 4: Request Explorer

Start Compose, open the dashboard and choose **Explore runtime demo → Generate demo traffic**. Select an actual captured request, expand a SQL event, copy its sanitized SQL or open it in the existing Analyzer. Three fixed local requests exercise one query, multiple queries and an intentional failure; no arbitrary target URLs or SQL execution controls exist.

See [the Explorer guide](docs/REQUEST_EXPLORER.md) for API filters/pagination, timing semantics, configuration, privacy and process boundaries. The dashboard and mounted Day 3 demo share one bounded in-memory collector in the same process. Standalone apps on other processes do not automatically appear; data is lost on restart. Runtime durations are measured; static findings are not runtime verification. The Day 4 slice did not include detection; Day 5 adds the workflow below.

## Day 5: Runtime intelligence

Open **Traces → Compare lazy and eager loading**. Inspect the potential N+1 finding, query groups and original SQL events; compare equivalent synthetic results with actual captured query counts. Analysis runs only on selected completed traces, without runtime AI, parameter tracking or SQL execution. See [rules, configuration and limitations](docs/RUNTIME_INTELLIGENCE.md) and [actual evidence](evidence/LOG.md).

## Day 6: Estimated PostgreSQL plans

On **SQL Analyzer**, choose **Get estimated PostgreSQL plan**, select a seeded example, then explicitly request the plan. PostgreSQL returns the real JSON plan for the managed synthetic fixture. This uses bounded allowlisted `SELECT` statements, bound literals and a restricted read-only role. It does not use `EXPLAIN ANALYZE` or execute the submitted query. Planner costs are units, estimated rows are estimates, and no measured time, loops, buffers or savings are inferred. See [the full plan guide](docs/EXECUTION_PLANS.md).

## Day 7: Database-only integration

For a local development/test PostgreSQL database, configure one explicit server-side profile in the root `.env`, restart the app, and open **Database**. Verify the profile, connect, inspect allowlisted catalog metadata and optionally choose the external Analyzer context. The profile uses a dedicated read-only login; QueryFlight never creates roles or changes target grants. Remote hosts require full TLS certificate verification. Estimated planning is separately opt-in and limited to supported base-table `SELECT` statements; it does not run `EXPLAIN ANALYZE`. Disconnect when finished. See the [database-only setup guide](docs/DATABASE_INTEGRATION.md) for exact settings, permissions, Docker networking and limitations. Do not configure production or valuable databases.

## Catch a performance regression

Run a [bounded benchmark and offline gate](docs/CI_INTEGRATION.md) or open **Baselines** to compare completed runs. The independent fixture returned 100 HTTP 503 responses during a controlled failure. Its p95 was slightly faster than the healthy run. The required error budget caught the regression. An instrumented order lookup independently failed its query budget at six queries and passed again at two.

[Workflow](.github/workflows/performance.yml) · [Example budgets](examples/performance/) · [Measured reports](evidence/day-13/) · [Desktop](evidence/screenshots/day-13-desktop.png) · [Mobile](evidence/screenshots/day-13-mobile.png)
