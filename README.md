# ![QueryFlight plane](docs/plane.svg) QueryFlight

## How much SQL hides behind a successful request?

**Test a backend locally with captured requests and synthetic PostgreSQL data.**

Five orders. Six SQL calls. The same response with two. QueryFlight shows which queries ran behind a request, lets you test indexes on isolated synthetic PostgreSQL data and catches regressions in CI. Run it locally without a hosted service or runtime AI.

[Quick start](#setup) · [Connect an application](docs/EXTERNAL_INTEGRATION.md) · [Engineering Flight Recorder](evidence/README.md) · [14-page PDF](evidence/flight-recorder/QueryFlight.pdf)

[![Preview of the local demo, sandbox trial and regression check](evidence/flight-recorder/preview.gif)](evidence/flight-recorder/README.md)

[Trailer · 0:59](evidence/flight-recorder/README.md#trailer) · [Technical demo · 4:09](evidence/flight-recorder/README.md#technical-demo) · [Release verification](docs/SUBMISSION.md)

[Watch both films in the Engineering Flight Recorder](https://panda-510.github.io/QueryFlight/) · [Download v1.0.0](https://github.com/panda-510/QueryFlight/releases/tag/v1.0.0)

## Built with Codex

I set the scope, froze features on Day 15 and made the release decisions. Codex helped plan, implement, test and review QueryFlight across the [20-day engineering lifecycle](evidence/README.md#eight-stages-of-engineering).

When my live PostgreSQL setup rejected all three tables despite passing CI, I reopened [R01](docs/RELEASE_QA.md#qf-r01-deployment-follow-up). Codex traced the mismatch to an outdated application container. After replacing only that container, all three tables passed compatibility checks and the source matched across five checkpoints.

Explore the [Engineering Flight Recorder](https://panda-510.github.io/QueryFlight/) and [recorded Codex exchanges](evidence/INTERACTIONS.md).

## Setup

Install Git, Docker with Compose v2 or newer, and Python 3 for the local secret-generation step. Use a trusted machine with free loopback ports 8000 and 5433. The first build needs internet access. These shell examples use a POSIX terminal.

```sh
umask 022
git clone --branch develop --single-branch https://github.com/panda-510/QueryFlight.git
cd QueryFlight
```

For the v1.0.0 archive, enter its extracted directory and start here. In a **fresh checkout** create four distinct random values. Keep the resulting file private. This command refuses to replace an existing configuration.

```sh
(
  umask 077
  python3 - <<'PY'
from pathlib import Path
import re, secrets
s = Path(".env.example").read_text()
for key in ("POSTGRES_PASSWORD", "PLAN_DB_PASSWORD", "SANDBOX_ADMIN_PASSWORD", "SANDBOX_INSTANCE_TOKEN"):
    s, count = re.subn("^" + key + "=.*", key + "=" + secrets.token_hex(32), s, flags=re.M)
    assert count == 1
with open(".env", "x") as f:
    f.write(s)
PY
)
docker compose up --build --wait --wait-timeout 180
docker compose ps
```

Open [QueryFlight](http://127.0.0.1:8000). Check [readiness](http://127.0.0.1:8000/api/health/ready) and [the seeded shop](http://127.0.0.1:8000/api/demo/summary). A new shop has 12 products, 8 customers, 16 orders and 32 order items. Choose **Explore demo** to try the instrumented application. In **SQL Analyzer**, try `SELECT * FROM orders` for a static finding without executing SQL.

The [earlier installation audit](evidence/acceptance/a.md) measured 15.248 seconds with prerequisites and warm caches. Allow time for downloads. Cold offline setup and five-minute human onboarding remain unverified.

### CLI

Use Python 3.12–3.14 for the backend. Install [uv](https://docs.astral.sh/uv/) to synchronize the locked backend environment. The repository wrapper uses that environment. Docker alone does not install the host CLI.

```sh
(cd backend && uv sync --frozen)
./queryflight --version
./queryflight status
printf '%s\n' 'SELECT id FROM orders WHERE id = 7' | ./queryflight --json analyze
```

The default service is `http://127.0.0.1:8000`. Set `QF_SERVICE` if using another loopback port. See [CLI commands](docs/CLI.md) and [local API documentation](http://127.0.0.1:8000/docs).

## Choose your integration

![Overview with store status and next steps](evidence/acceptance/f-home-1440.png)

| Start with | What you can learn | What you need |
| --- | --- | --- |
| [Database Explorer](docs/EXTERNAL_INTEGRATION.md) | Inspect catalog metadata, fingerprint SQL, review estimated plans and test changes in a private sandbox | A restricted PostgreSQL development login |
| [API Benchmark](docs/API_BENCHMARKING.md) | Measure HTTP latency, throughput, status codes and errors for an authorized endpoint in any framework | An isolated HTTP test service |
| [Request Explorer](docs/REQUEST_EXPLORER.md) | Correlate requests with cursor timings, repeated statements and possible N+1 patterns | [FastAPI middleware and SQLAlchemy listeners](docs/RUNTIME.md) in the application process |

The first two workflows are independent and require no application source edits. Connecting a database does **not** redirect API traffic. A benchmark sends real requests to the application and can change its data. Never use production targets.

## Trace → Analyze → Simulate → Optimize → Verify → Protect

1. **Trace** five orders in Explore demo. [Compare loading strategies](docs/REQUEST_EXPLORER.md) to see six cursor calls versus two with equivalent results. Repetition alone cannot prove N+1.
2. **Analyze** a [SQL statement](docs/SQL_ANALYSIS.md) without executing it. Optional [estimated plans](docs/EXECUTION_PLANS.md) report planner units, never elapsed time.
3. **Simulate** up to one million synthetic rows across supported tables in a [separate sandbox](docs/DATABASE_SANDBOX.md). [Scale Lab](docs/SCALABILITY_SIMULATION.md) replaces that dataset at selected sizes.
4. **Optimize** by [testing a temporary index](docs/INDEX_EXPERIMENTS.md). Check result equality, timings, build cost and rollback.
5. **Verify** an authorized endpoint manually or [import Swagger, OpenAPI or Postman](docs/API_IMPORT.md). Confirm writes and totals of 1,000 or more including warm-ups. Check errors alongside throughput and latency.
6. **Protect** a comparable [baseline](docs/PERFORMANCE_BUDGETS.md) with a [CLI and GitHub Actions gate](docs/CI_INTEGRATION.md).

[Architecture diagrams](docs/ARCHITECTURE.md) · [Measured results and failed trials](docs/MEASUREMENTS.md) · [Acceptance matrix](evidence/acceptance/MATRIX.md)

## Independent application example · Day 15

We tested the [Full Stack FastAPI Template 0.12.0](https://github.com/fastapi/full-stack-fastapi-template/tree/84c5a9e11a9e58262599e3d772f5386924e02ca7) backend with PostgreSQL 17.12. A restricted profile inspected its real item and user tables. A temporary B-tree on `item.created_at` changed the synthetic latest-items plan from a sequential scan and sort to an index scan. Median execution time was 4.708 ms before and 0.007 ms after on 50,000 synthetic items. The index took 9.74 ms to build. This measures an isolated SQL experiment, not an application speedup.

Two authenticated list runs each returned 50 HTTP 200s with zero timeouts. The second run had p95 of 5.17 ms and p99 of 5.95 ms. [Reproduce the example](examples/day-15/README.md) or [inspect the acceptance evidence](evidence/day-15/README.md).

The [hardened Docker control](evidence/final-hardening/PERFORMANCE.md) completed **1,000,000 loopback requests** with ten workers, zero failures or timeouts and 2,875.996 successful responses/s. A separate single-column PostgreSQL control committed 1,000,000 distinct synthetic keys in 3.620475 s. These controlled workloads do not predict production capacity.

## Catch a regression

Save a baseline from the eager trace. Compare the lazy version for the same workload, dataset and environment against a maximum of two queries. Six calls fail that budget. [Replay recorded HTTP controls](docs/EXTERNAL_INTEGRATION.md#protect-the-result) or [wire the gate into CI](docs/CI_INTEGRATION.md).

## Security and limits

Use [the local request contract](docs/SECURITY.md#inbound-management-contract) for direct calls. The app runs non-root with 2 CPUs, 1 GiB and 64 MiB temporary storage. The sandbox database has a separate one-CPU, 768 MiB limit. Check free space before generating data. The [verified controls](evidence/final-hardening/PERFORMANCE.md) used disposable local targets.

Use PostgreSQL 12+ with a [standalone reader](docs/DATABASE_INTEGRATION.md), an IPv4 DNS alias without underscores and verified TLS off loopback. Effective PUBLIC create or column write permissions can prevent connection. Partition families, inheritance and complex constraints or indexes can prevent accurate recreation. Never edit source tables for compatibility. For a host package called `app` use [checkout-root imports](docs/RUNTIME.md#integration) and the [independent example](evidence/final-hardening/HOST.md). Keep one backend worker.

Review [import limits](docs/API_IMPORT.md#when-an-operation-is-disabled). Use verified HTTPS for authentication. Custom CA upload is PostgreSQL-specific. HTTP custom CA upload, OAuth exchanges and multipart workloads are unsupported.

- Keep the unauthenticated dashboard on loopback and isolate container networks. One process shares up to five temporary profiles, one active external pool and eight dynamic HTTP origins. HTTP origins can resolve to [multiple IPv4 addresses](docs/API_BENCHMARKING.md), with one verified destination per run. PostgreSQL still requires one stable IPv4 answer.
- PostgreSQL is the only supported target database. SQLite stores local application metadata. Database-only workflows read catalogs and optional estimated plans. Only the private sandbox runs measured SQL experiments.
- Secrets are supplied at runtime. Do not put credentials in URLs, public IDs, descriptions, screenshots or issue reports. Up to five public collection templates can resume in the browser. Re-enter private headers, values and bodies after reload. Temporary registrations disappear on restart. Explicitly [saved HTTP approvals](docs/SECURITY.md#saved-origins) persist and require address revalidation. Revoke them separately from clearing the browser.
- No automatic OAuth login, Postman script execution, universal SDK or cross-process trace collection. See [networking and limitations](docs/EXTERNAL_INTEGRATION.md). Linux host-gateway and remote installations remain unverified.

## Troubleshooting and cleanup

| Symptom | Action |
| --- | --- |
| Port already allocated | Set `APP_PORT` and `POSTGRES_PORT` to free ports before starting. Update the browser URL and CLI service accordingly. |
| Permission denied under /app/app | Rebuild the hardened app image and check mount permissions. The non-root container needs readable source files. Clone with a standard 022 umask, keeping secrets separately restricted. |
| App unhealthy | Check `docker compose ps` and private local logs. Changing a password in .env does not rotate credentials in an existing volume. |
| Cannot reach a target | Container localhost refers to the container. Use a shared network alias or Docker Desktop host.docker.internal. Check DNS, CA trust, hostname and grants. |
| Profile changed or import rejected | Reload and reselect the profile. Use direct specification documents, remove unsupported references or configure the endpoint manually. |

Pause with `docker compose stop` and resume with `docker compose start`. Run `docker compose down` to stop and preserve volumes. Restart with `docker compose up --wait`. Only for a disposable project, `docker compose down --volumes` deletes its database and metadata volumes. Never remove unrelated projects or volumes.

See [retained audit resources](docs/TESTING.md#retained-pre-hardening-acceptance-volumes) for cleanup on the original test host.

## Development and license

See [contributing](CONTRIBUTING.md), [platform coverage](CONTRIBUTING.md#support-matrix), [security reporting](SECURITY.md) and [dependency notices](docs/THIRD_PARTY.md). Read the [architecture](docs/ARCHITECTURE.md), [testing guide](docs/TESTING.md), [Git workflow](docs/GIT.md) and [evidence log](evidence/LOG.md). [Report an issue](https://github.com/panda-510/QueryFlight/issues) with versions and a sanitized synthetic reproduction. Keep contributions focused and include regression tests.

Copyright 2026 Aditya Panda. Original QueryFlight material is licensed under [Apache 2.0](LICENSE). See [NOTICE](NOTICE) and [third-party terms](docs/THIRD_PARTY.md). The external example has its own [MIT license](https://github.com/fastapi/full-stack-fastapi-template/blob/84c5a9e11a9e58262599e3d772f5386924e02ca7/LICENSE).
