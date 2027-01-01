# Verification strategy
Unit: SQL normalization, repeated fingerprint heuristic, percentile calculation, baseline compatibility and thresholds, validation and redaction.
Integration: real PostgreSQL seeded fixture, request-to-query correlation, concurrent request isolation, failed SQL cleanup, index experiment, deterministic seed, timeouts and cleanup.
E2E: Playwright run demo, inspect trace, start benchmark, view comparison and baseline. Check mobile overflow and keyboard focus.
Safety: reject arbitrary URLs/SQL, excessive dataset sizes, concurrent jobs, invalid IDs. No production credentials. Verify hosted quotas.
CI: run backend lint/tests and frontend lint/typecheck/build on PRs; integration with PostgreSQL service; E2E when environment supports it. Never claim checks passed without actual output. Keep timing assertions tolerant; use query counts and invariants for stable CI.

## Day 1 checks

Run commands in README.md. Unit tests exercise password-safe configuration, dependency-independent liveness and SPA/API route separation. Integration tests require explicit opt-in and the exact disposable database name `queryflight_test`; they cover real PostgreSQL fixture reproducibility/idempotence, foreign-key joins, order totals and pagination, invalid bounds, configured statement timeout, SQLite persistence, and dependency failure responses. These tests are destructive only to the configured test schema; never use a database containing valuable data under that name.

Playwright runs Chromium at 1440×1100 and 390×844. The real API journey checks readiness, a five-order response, navigation and direct reload, skip-link keyboard access, absence of page errors and document overflow. Additional tests deliberately intercept HTTP responses to exercise loading, empty, error, retry and degraded-service states. These intercepted responses must not be described as measured backend results.

Screenshots are saved under `evidence/screenshots/`; inspect them visually before claiming UI review. CI uploads screenshots and failure traces. Current CI is a configured workflow until a remote run URL is available. No Day 2+ tests or performance measurements are claimed by the foundation suite.

## Day 2 checks

The owner-approved static-analysis milestone supersedes the original Day 2 tracing plan. See [SQL_ANALYSIS.md](SQL_ANALYSIS.md) for parser limits and rules. `test_analysis.py` covers AST/clauses/CTEs/nested queries/PostgreSQL syntax, fingerprint invariants, every rule's positive/negative cases and false-positive regressions. `test_analysis_api.py` uses a database-free app, real spawned workers, bounded requests, sanitized failures, capacity, timeout cleanup and OpenAPI validation. The integration suite verifies submitted static DELETE text does not modify the synthetic orders.

`frontend/tests/analyzer.spec.ts` exercises real analysis, fingerprints, examples, evidence expansion, CTE/window details, parsing errors, editing, byte-limit controls and reload. Deliberately intercepted responses test loading, capacity errors and stale-response cancellation; they are not real performance measurements. Both viewport projects run with two workers, matching local analyzer capacity. No external runtime requests or page errors are allowed in the primary analyzer journey. Screenshot review includes empty, loading, findings, structure/no-findings and errors in the existing light theme. Final observed counts and run links belong in evidence/LOG.md, not inferred from test definitions.

## Day 3 runtime verification

`test_instrumentation.py` covers request lifecycle, IDs, normalized routes, privacy, concurrent contexts, cancellation/cleanup, streaming/send failures, background context closure, collector failure, capacity and SQL sanitization/cache bounds. `test_instrumentation_postgres.py` uses the explicitly opted-in disposable PostgreSQL database to verify cursor association/order/failure, concurrent sync and async requests, capacity, background SQL exclusion, fail-open behavior, duplicate registration/removal and opt-in source metadata. Existing Day 1/2 tests are unchanged. `scripts/benchmark_instrumentation.py` is a read-only, reproducible experiment, not a timing assertion in CI. See RUNTIME.md and recorded evidence for measured values and limitations.

## Proposed integration acceptance checks

Historical planning checklist. For actual outcomes see the [acceptance matrix](../evidence/acceptance/MATRIX.md) and [subsequent hardening](../evidence/final-hardening/README.md).

- Verify each mode independently: database-only with no SDK and least-privilege PostgreSQL access; API-only with no application modification and no SQL/N+1 attribution claims; full instrumentation using Day 3 contracts and supported-driver coverage.
- Test authorized targets, request/concurrency/time budgets, explicit state-changing configuration, timeouts and failure cleanup. Run writes, index changes and optimization measurements only on isolated fixtures; hosted tests reject arbitrary target URLs/database connections.
- Keep static findings, estimated plans and actual execution measurements distinguishable. Record workload, dataset, warmup, samples, concurrency, errors, environment and versions for benchmarks and compatible branch comparisons.
- Test masking on collection, persistence, display and exported reports; verify retention, sampling and overhead controls when implemented. Use synthetic secrets in tests, never real credentials.
- Exercise deterministic budget pass/fail cases and an actual GitHub Actions regression-gate run before claiming enforcement. Existing lint/test/build CI is not evidence of a performance gate.
- Verify self-hosted runtime with network access disabled after documented artifact preparation. Test optional GitHub/GitLab connector behavior separately; offline runtime does not imply offline installation or offline remote integrations.

For the five-minute usability target, use a fresh supported existing-project fixture and a developer unfamiliar with its QueryFlight setup. Start timing at the documented installation entry point; stop at the first valid profile visible in the local dashboard. Record prerequisites, hardware, OS, network/cache state, installation/download time, configuration steps, errors and assistance. Report cold-install and prepared-artifact runs separately with individual durations and success counts; do not exclude setup time silently or infer a universal claim from one run. No such usability trial has been performed.

## Strict delivery verification windows

Follow [PLAN.md](PLAN.md): tests remain part of each feature slice before the Day 15 freeze. Day 16 consolidates functional/integration coverage; Day 17 checks security and measured performance; Day 18 verifies Docker packaging and fresh/prepared-offline installation; Day 19 reconciles documentation/demo/evidence; Day 20 performs final acceptance, release and submission. These days do not authorize new features or extend the deadline. Verify only implemented P1 capabilities; P2 is outside challenge acceptance. Missing mandatory functionality requires an approved scope decision, not an invented passing result.

For documentation-only changes, run Markdown parsing, relative-link validation, scope/consistency review and diff checks. No full local application suite is required when source, dependencies, tests and workflows are unchanged. Existing GitHub Actions still run under repository policy for a PR; wait for actual latest-head results before an authorized merge.

## Day 4 Explorer verification

`test_explorer.py` independently checks summary/detail projection, compact/canonical UUID lookup, bounds, deterministic ordering and ties, search/method/status filters, retained statistics, missing/evicted/empty snapshots, concurrent collection/retrieval, privacy, failure/truncation and response-size bounds. A real PostgreSQL test mounts the demo in the dashboard process and verifies one-query, multi-query/truncated and failed SQL traces without retrieval recursion. Existing runtime regressions remain intact.

`explorer.spec.ts` includes a real local capture → query inspection → clipboard → static Analyzer journey in both existing viewports. Separate intercepted fixtures cover pagination/filter requests, loading/empty/error/retry, eviction, stale-detail cancellation, long untrusted SQL/source/truncation, missing SQL, unsupported analysis and nonoverlapping demo execution. Fixture screenshots are UI-state evidence only. The foundation navigation assertion now expects the implemented Explorer; existing overview/health/analyzer checks remain. Record actual suite results and representative screenshot review in evidence/LOG.md.

## Day 5 runtime intelligence

`test_runtime_analysis.py` independently verifies grouping arithmetic, version separation, inclusive thresholds, conservative N+1/false positives, writes/retries/catalog handling, merged observations, empty/missing/truncated/zero evidence, parsing/finding caps, concurrency, configuration and privacy/failure safety. `test_runtime_demo_postgres.py` verifies equivalent five-order/ten-item results with six lazy versus two eager SQL events and one healthy event, including concurrent requests. Existing Day 1–4 tests remain, including SQL redaction and response-size bounds; the healthy demo's additive trace ID is verified against its retained trace.

`runtime-findings.spec.ts` exercises the actual captured comparison, evidence/group disclosure, keyboard event navigation and Analyzer handoff in both viewports. Synthetic intercepted fixtures separately cover loading/partial/unavailable/error and overlap prevention. Real tests assert counts and absence of targeted N+1 on controls, not fragile latency thresholds. Existing Explorer selectors now explicitly target original SQL-event disclosures. Optional engine-only microbenchmark conditions are in [RUNTIME_INTELLIGENCE.md](RUNTIME_INTELLIGENCE.md); it is not a timing gate. Actual counts/results/screenshots and failed-then-fixed checks belong in evidence/LOG.md.


## Day 6 estimated plans

`test_plans.py` covers the positive SQL AST allowlist, rejection of writes, multi-statements, CTEs, subqueries, functions, locks, foreign schemas and unresolved placeholders; it also checks literal binding, pagination bounds, unknown-node preservation, redaction and plan-tree caps. Opt-in `test_plans_postgres.py` provisions the restricted role only against the disposable `queryflight_test` database, verifies genuine PostgreSQL-generated scan/index/join/sort/aggregate trees, proves role read-only and table grants, checks literal redaction, and rejects unsupported SQL. Never point these integration tests at a valuable database.

`plans.spec.ts` verifies the static Analyzer makes no plan request until the user explicitly asks, then fetches database-produced index, join and aggregate plans. It covers unsupported-function feedback, mobile overflow, browser errors and screenshots at both existing viewport sizes. Plan examples are real planner choices on the fixed synthetic fixture; no forced planner settings or timing claims are used.

## Day 7 database-only integration

`test_database_integration.py` must run only through the disposable `queryflight_test` service. It provisions a random temporary schema and restricted login, validates permissions, status and disconnect, inspects actual PostgreSQL catalogs, checks conservative schema observations and fetches an eligible external estimated plan. It asserts that an attempted write fails and that fixture table rows remain unchanged. Temporary objects and database grants are removed during teardown. Configuration tests reject remote TLS disablement. The external demo fixture is a separate synthetic PostgreSQL service started only by the `database-demo` Compose profile.

`database.spec.ts` covers profile verification/activation, actual schema/table/index metadata, absence of application row content, schema-aware Analyzer integration, an external estimated plan, disconnect and browser errors. The database lifecycle is exercised once against the shared single-process profile, and the same page is then resized to 390px for mobile screenshot/overflow verification; this avoids parallel test workers mutating one process-local profile. The full suite also runs other existing desktop/mobile coverage. Record a skipped duplicate database lifecycle as skipped, not as a second mobile workflow pass.

## Day 8 isolated schema sandbox

`test_sandbox.py` has deterministic type/request-boundary unit checks plus a real PostgreSQL integration test gated by `RUN_SANDBOX_TESTS=1`. Run it only through `docker compose --profile test run --build --rm test uv run --frozen pytest -q tests/test_sandbox.py`. It asserts the source is exactly disposable `queryflight_test`, provisions only a random temporary schema, exercises missing-FK-dependency and generated-column reports, recreates an identity/PK/unique/FK/index subset, verifies the target catalog and zero target rows, compares source row counts/catalog relation counts before and after, and deletes the manager-owned sandbox twice safely. Teardown removes only that test schema. The test never points at the managed demo database.

`database.spec.ts` performs the real external-fixture browser workflow once in its desktop project because the source profile and sandbox lifecycle are process-local/shared. It demonstrates that `app.orders` is blocked with unsupported-object and missing-dependency information, selects `app.sandbox_subjects` with keyboard input, previews/recreates it, checks the actual verified index and empty target, and confirms deletion. A narrowly intercepted HTTP 500 checks the UI's failed-create message and confirms it continues to show the real `deleted` state; it is not presented as a real database failure. The same test completes the existing Day 7 Analyzer/plan workflow. It changes the viewport to 390×844 and checks mobile overflow; the duplicate Playwright mobile project is intentionally skipped to avoid racing/repeating the process-global lifecycle. The test records this reason in code and captures actual Day 8 screenshots under `evidence/screenshots/day-08-*`.

For final verification run the complete backend suite in the Compose `test` profile with both PostgreSQL test flags enabled by Compose, backend Ruff lint/format checks, frontend lint/typecheck/build, and the isolated `database.spec.ts` browser journey. Compose configuration and ready-state healthchecks are part of the Day 8 startup verification. Do not use production or employer databases. PostgreSQL volume storage has no enforced hard disk quota and must be reported as such.

## Day 9 update

Run docker compose --profile test run --build --rm test uv run --frozen pytest -q tests/test_sandbox.py before the shared database browser journey. Keep the separately gated scale checkpoint out of routine CI. See [generation details](SYNTHETIC_DATA.md).

## Day 10

Run the complete Compose test suite, including tests/test_experiments.py and tests/test_sandbox.py. The [opt-in scale command](INDEX_EXPERIMENTS.md) separately exercises a million rows. database.spec.ts uses real PostgreSQL with both viewport widths. experiments.spec.ts controls HTTP responses for cancellation and failure presentation. The backend cancellation tests wait for real PostgreSQL sleep inside test-only CREATE INDEX and EXPLAIN statements.

## Day 11

Run backend/tests/test_simulations.py and the Compose tests/test_sandbox.py simulation cases. The [separate scale checkpoint](SCALABILITY_SIMULATION.md) requires an operator opt-in. Run the shared real browser lifecycle once before assessing its two viewport screenshots. scale-lab.spec.ts uses controlled responses for resource errors, cancellation and recovery. Keep real database and browser lifecycles sequential on a dedicated Compose project.

## Day 12

Run the complete Compose backend suite. The HTTP tests start an independent loopback fixture. For browser tests use the [disposable fixture configuration](#disposable-commerce-acceptance). The api-benchmark project depends on the desktop and mobile projects to prevent overlap with sandbox mutations. It verifies light desktop and dark mobile viewports, including an actual confirmed POST and downloaded report. Run [CLI verification](CLI.md) separately against a dedicated instance. The benchmark checkpoint is operator-only.

## Day 13 performance gates

Run the regular Compose test and browser suites plus [the isolated gate controls](CI_INTEGRATION.md). The example requires the api-demo fixture. Never run the harness on a shared application. The browser checks use live completed traces and a real downloaded report.

## Day 16 UI and integration

Use the [disposable fixture configuration](#disposable-commerce-acceptance). Run the packaged application on port 8000. In frontend run npm ci, npm run lint, npm run typecheck, npm run build and PLAYWRIGHT_BASE_URL=http://localhost:8000 npm run test:e2e. Set QF_CAPTURE_UI=1 only to regenerate the twelve desktop and twelve mobile route screenshots. Older tests also write their original evidence paths, so use a disposable checkout for capture.

For development run npm run dev -- --port 5196 --strictPort in frontend. In a second terminal there run PLAYWRIGHT_BASE_URL=http://127.0.0.1:5196 npx playwright test tests/workspace.spec.ts. Vite preserves the incoming Host for /api. Use the same local origin for the page and its relative API requests. Never rewrite an arbitrary Origin to satisfy the backend.

Run the backend suite separately from browser sandbox tests or assign different Compose projects. Use a fresh persistent Chromium profile with disposable credentials. Approve the independent API alias, import a GET, complete a small run and create a baseline. Reopen the browser, restart app, then recreate only app with the original metadata volume. Verify preview, saved measurements and disconnected database reconnection after each boundary. Revoke, restart and expect HTTP 409 on preview. Use controlled resolver fixtures for changed answers. Never point these checks at a public service.

## Day 17 scalable HTTP verification

Use separate Compose projects for backend and browser verification as above. Recreate the synthetic api-fixture if updating an older running service. Run scripts/check_cli.py and scripts/check_regression.py as documented for the isolated local project. Run Playwright with QF_CAPTURE_17=1 for the rate-limit screenshots. The large browser test starts the million-request preset, navigates, reloads and cancels early. It checks that only one start was submitted. The completed volume trials below are separate.

From backend with the locked virtual environment, point the following loop at a fresh output directory. The verification tool creates an ephemeral HTTP/1.1 service on 127.0.0.1. It has no configurable destination. Each invocation runs the real preview, confirmation, scheduler, pinned transport, counters and cleanup. An independent process counts received requests and open connections. No public service is involved.

```sh
output=$(mktemp -d)
for n in 1000 10000 100000 1000000
do
  .venv/bin/python -m scripts.verify_http_scale --requests "$n" --output "$output" || break
done
```

Review both JSON files per size. Check that independently received counts match successful calls, live connections and workers return to zero, the permit is released and memory and snapshot growth stabilize. CPU percentages use one logical CPU as 100%. Do not compare timings across machines without controlling load, runtime and network conditions.

For the second million-request configuration, use a fresh directory from the same backend environment.

```sh
output=$(mktemp -d)
.venv/bin/python -m scripts.verify_http_scale --requests 1000000 --workers 4 --timeout 30 --output "$output"
```

Repeat in another empty directory with `--workers 1 --timeout 30` for the single-worker control. The verifier writes both files before asserting that the fixture received every request and that all succeeded. Preserve failed trials too. See [recorded measurements](../evidence/day-17/README.md).

### HTTP method and configuration verification

Run `docker compose --profile test run --build --rm test uv run --frozen pytest -q tests/test_crud_http.py tests/test_http_benchmark.py` in the configured disposable project. The CRUD test requires RUN_POSTGRES_TESTS=1 and queryflight_test. It starts an independent HTTP receiver and a separate loopback management listener, executes the CLI in subprocesses, checks actual inserts and mutations and closes the PostgreSQL session to discard its temporary table. It uses no persistent application tables. The packaged Playwright suite covers the single-request preset and private-field clearing.

## Day 18 verification

Use the [Day 18 record](../evidence/day-18/README.md) and [review handoff](../evidence/day-18/REVIEW.md). Keep backend tests separate from browser tests and use disposable volumes. The combined opt-in suite uses the four-scale test's documented storage allowance. Leave the free-space reserve in effect.

```sh
DATASET_MIB=4096 docker compose -p qf18verify --profile test run --rm --build \
  -e QF_LARGE=1 -e QF_INDEX_LARGE=1 -e QF_SCALE_LARGE=1 \
  test uv run --frozen pytest -q -rs --tb=short
```

For prepared offline verification, build the app image in advance and have postgres:17-bookworm locally. In a disposable Compose override set the app image to that prepared tag and mark the default network internal. Keep sandbox-private internal. Start a separate project with `up --pull never --no-build --wait`. Inspect both networks and run HTTP checks from inside the app container against loopback port 8000. Confirm the HTML shell, readiness, demo orders, eager runtime demo and trace list. This tests prepared runtime without an external route. A cold image download or installing dependencies offline is outside this check.

Use a separate browser project for the database-demo and api-demo profiles. Run the complete Playwright suite in a disposable source copy because screenshot tests write milestone-specific paths. Exercise all routes with QF_CAPTURE_UI=1. Compare desktop and mobile output before preserving selected screenshots. Use the [participant protocol](USABILITY_ACCEPTANCE.md) separately.

## Prepare the demo stack

Use a second, fresh clone with the [setup prerequisites](../README.md#setup) plus uv. Skip the basic .env and startup blocks. In the repository root with **no** existing .env, use this version of the CI generator with exclusive file creation. Use a new project name, free ports and no inherited configuration overrides. Stop on any error.

```sh
(
  umask 077
python3 - <<'PY'
import secrets
from pathlib import Path

values = {
    "QF_API_TARGETS": "http://api-fixture:9090=fixture",
    "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
    "PLAN_DB_PASSWORD": secrets.token_urlsafe(32),
    "SANDBOX_ADMIN_PASSWORD": secrets.token_urlsafe(32),
    "SANDBOX_INSTANCE_TOKEN": secrets.token_urlsafe(32),
    "EXTERNAL_FIXTURE_OWNER_PASSWORD": secrets.token_urlsafe(32),
    "EXTERNAL_DATABASE__NAME": "Existing application dev",
    "EXTERNAL_DATABASE__ENVIRONMENT": "development",
    "EXTERNAL_DATABASE__HOST": "external-db",
    "EXTERNAL_DATABASE__PORT": "5432",
    "EXTERNAL_DATABASE__DATABASE": "queryflight_external",
    "EXTERNAL_DATABASE__USERNAME": "queryflight_reader",
    "EXTERNAL_DATABASE__PASSWORD": secrets.token_urlsafe(32),
    "EXTERNAL_DATABASE__SCHEMAS": "app",
    "EXTERNAL_DATABASE__ALLOW_ESTIMATED_PLANS": "true",
    "EXTERNAL_DATABASE__SSLMODE": "verify-full",
    "EXTERNAL_DATABASE__SSLROOTCERT": "/run/external-ca/server.crt",
}
with Path(".env").open("x") as out:
    for key, value in values.items():
        print(f"{key}={value}", file=out)
PY
)
```

Then start both disposable profiles. Keep this shell for the session.

```sh
export COMPOSE_PROJECT_NAME=qfownercheck APP_PORT=8088 POSTGRES_PORT=5588
export QF_SERVICE=http://127.0.0.1:8088
docker compose --profile database-demo --profile api-demo up --build --wait --wait-timeout 180
(cd backend && uv sync --frozen)
./queryflight --json status
```

Open [the temporary installation](http://127.0.0.1:8088) in a fresh browser profile. Follow the [walkthrough](../evidence/acceptance/OWNER.md) from step 2. Use `docker compose --profile database-demo --profile api-demo down` in this project after deleting the sandbox. Volumes remain. Keep the private .env with them. The browser test suite below uses separate default ports and a different project.

## Disposable commerce acceptance

Use a **fresh** project with a distinct Compose project name and private fixture secrets. The normal README configuration alone will not initialize external-db. In a disposable checkout with no .env file, use the Python block in the “Create ephemeral local configuration” step of [Compose browser CI](../.github/workflows/ci.yml) under umask 077. This supplies separate random fixture owner and reader passwords, the app schema, external-db host, verify-full CA path, explicit fixture planning permission and HTTP fixture registration. Never point these tests at an existing project.

```sh
export COMPOSE_PROJECT_NAME=qfacceptance
docker compose --profile database-demo --profile api-demo up --build --wait --wait-timeout 180
(cd frontend && npm ci && npx playwright install chromium && npm run test:e2e)
```

Use only a trusted local checkout and the dedicated Compose fixture. The seed script writes to the disposable test server as fixture owner. It does not reset existing tables. QueryFlight connects separately with a restricted reader and verifies the TLS hostname and CA. After the normal browser suite run the following from the repository root.

```sh
docker compose --profile database-demo exec -T external-db \
  psql -U external_owner -d queryflight_external < scripts/acceptance-store.sql
cd frontend
npx playwright test -c playwright.acceptance.ts
```

Use PLAYWRIGHT_BASE_URL when selecting a different loopback port. The source snapshot helper runs only in the test harness with synthetic rows. It hashes ordered row content and counts, schema dump including indexes and constraints, and sequence positions and is_called flags before and after deletion. Compare two separate baseline-only scale exports. Paired index runs are excluded from the budget importer. See the [QA record](RELEASE_QA.md).

## Retained pre-hardening acceptance volumes

This host retained 18 isolated volumes after the [8940c85 audit](../evidence/acceptance/README.md#safety-and-source-preservation). The Compose project labels were checked again during Day 19. These are separate from the later PR 22 test resources, which were removed. The following inventory is specific to the original audit host. New installations do not need these volumes.

| Compose owner | Scope | Volumes |
|---|---|---:|
| qfgatea | Fresh setup | 4 |
| qfgateaoff | Prepared offline startup | 4 |
| qfgateb | TLS database fixture | 6 |
| qfgated | HTTP controls | 4 |

Each project has external CA, metadata, PostgreSQL and sandbox storage. The database fixture also owns the external demo database and private certificate volumes. Treat their contents as private. Do not export or publish them. Inspect labels and container references without opening files.

```sh
for project in qfgatea qfgateaoff qfgateb qfgated; do
  docker volume ls -q --filter "label=com.docker.compose.project=$project"
done
```

No volumes were removed during Day 19. If the owner later authorizes permanent removal, check each exact volume with `docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' "$volume"` and `docker ps -a --filter "volume=$volume"`. Confirm the label, intended contents, absence of consumers and retention decision before `docker volume rm "$volume"` for that named volume only. Stop on any mismatch. Never use global pruning for this task.
