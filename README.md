# QueryFlight

Find expensive SQL patterns, test an index on synthetic data, and check whether an API meets a performance budget. QueryFlight runs locally for backend engineers and teams working with **PostgreSQL**. It needs no AI service or external API key.

| Start with | What you can learn | What you need |
| --- | --- | --- |
| [Database Explorer](docs/EXTERNAL_INTEGRATION.md) | Inspect catalog metadata, fingerprint SQL, review estimated plans and test changes in a private sandbox | A restricted PostgreSQL development login |
| [API Benchmark](docs/API_BENCHMARKING.md) | Measure HTTP latency, throughput, status codes and errors for an authorized endpoint in any framework | An isolated HTTP test service |
| [Request Explorer](docs/REQUEST_EXPLORER.md) | Correlate requests with cursor timings, repeated statements and possible N+1 patterns | [FastAPI middleware and SQLAlchemy listeners](docs/RUNTIME.md) in the application process |

The first two workflows are independent and require no application source edits. Connecting a database does **not** redirect API traffic. A benchmark sends real requests to the application and can change its data. Never use production targets.

![Index experiment comparing an inventory query before and after a temporary B-tree](evidence/day-15/experiment-1440.png)

## Setup

Install Git, Docker with Compose v2 or newer, and Python 3 for the local secret-generation step. Use a trusted machine with free loopback ports 8000 and 5433. The first build needs internet access. These shell examples use a POSIX terminal.

```sh
umask 022
git clone --branch develop --single-branch https://github.com/panda-510/QueryFlight.git
cd QueryFlight
```

In a **fresh checkout** create four distinct random values. Keep the resulting file private. This command refuses to replace an existing configuration.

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

### CLI

Install [uv](https://docs.astral.sh/uv/) to synchronize the locked backend environment. The repository wrapper uses that environment. Docker alone does not install the host CLI.

```sh
(cd backend && uv sync --frozen)
./queryflight --version
./queryflight status
printf '%s\n' 'SELECT id FROM orders WHERE id = 7' | ./queryflight --json analyze
```

The default service is `http://127.0.0.1:8000`. Set `QF_SERVICE` if using another loopback port. See [CLI commands](docs/CLI.md) and [local API documentation](http://127.0.0.1:8000/docs).

## Inspect your PostgreSQL database

1. Prepare a [dedicated reader](docs/DATABASE_INTEGRATION.md#restricted-login-example) with schema usage and table SELECT privileges. From Overview choose **Connect database**, then enter the connection name, host, port, database, credentials, schemas and timeout.
2. Use verified TLS with a matching hostname. Supply the public CA certificate if needed. Inspect and confirm the resolved IP, choose **Test and save**, then **Connect**. Re-enter credentials on replacement or restart. Disconnect closes the pool. Remove the profile to release its saved credentials.
3. Select the external context in SQL Analyzer. Review [schema findings](docs/DATABASE_INTEGRATION.md) and optionally authorize [estimated plans](docs/EXECUTION_PLANS.md). Estimated costs are planner units. They do not measure elapsed time.
4. In [Performance Lab](docs/DATABASE_SANDBOX.md), select supported tables and their parents. Review omitted defaults in the compatibility preview and create an empty sandbox. Owned serials use fresh local identities. [Generate synthetic data](docs/SYNTHETIC_DATA.md) using explicit row counts and a seed.
5. Compare the same SELECT before and after a temporary [index](docs/INDEX_EXPERIMENTS.md). Check execution samples, plans, build cost and rollback. [Scale Lab](docs/SCALABILITY_SIMULATION.md) compares dataset sizes. Delete the sandbox when finished.

## Benchmark an API

1. Run a dedicated test instance with isolated data, payments, mail and webhooks. Open **Import APIs**, enter its exact HTTP(S) origin, inspect the address and confirm. The grant covers all supported routes and methods on that origin. Revoke it when finished.
2. Preview a direct Swagger/OpenAPI document or upload JSON, YAML or a Postman collection. Review unsupported operations, select endpoints, set a base URL and assign a public workload ID. [Supported subsets and examples](docs/API_IMPORT.md) cover Swagger 2.0, OpenAPI 3.0/3.1 and Postman v2 collections.
3. Alternatively, choose **Benchmark endpoint** and enter the method and URL manually. Supply runtime variables, headers, expected statuses and any body. Choose no auth, Basic, bearer or an API key. Prefer verified HTTPS and header-based keys. Obtain tokens separately.
4. Choose a preset or set requests, concurrency, rate, warm-ups and timeouts. Validate the preview. Confirm writes and any workload totaling at least 1,000 calls explicitly. Start one endpoint at a time and export the result. Cancellation cannot undo completed writes.
5. Read p95 and p99 alongside failures and sample count. With 50 requests, nearest-rank p99 is the slowest observation. A small local run cannot establish production reliability.

The [HTTP benchmark](docs/API_BENCHMARKING.md#choosing-a-workload) accepts up to **1,000,000 total requests including warm-ups** with up to 50 workers. Use **Single request** for a first live call. Only increase the workload on a service approved for that volume. Check goodput alongside total throughput. HTTP 429 responses count as failures even when they arrive quickly. Large trials use approximate percentiles. A single worker completed 1,000,000 loopback calls in 378.355 seconds with all receipts independently counted. Two early concurrent trials included timeouts. After isolating worker connections, ten workers completed all 1,000,000 calls in 269.048 measured seconds at the original five-second timeout. These results apply only to the local two-byte fixture. See the [controlled loopback measurements and resource limits](evidence/day-17/README.md).

GET, HEAD, OPTIONS, POST, PUT, PATCH and DELETE work through the dashboard and CLI workload files. For a disposable write target, try a JSON body such as `{"label":"fixture-{{qf:sequence}}"}`. Each attempt receives its own number. The [request guide](docs/API_BENCHMARKING.md#validate-one-request) covers body formats, parameters and credentials. See [independent PostgreSQL CRUD verification](evidence/day-17/HTTP.md).

![Authenticated inventory list benchmark](evidence/day-15/benchmark-1440.png)

## Example from an independent application

We tested the [Full Stack FastAPI Template 0.12.0](https://github.com/fastapi/full-stack-fastapi-template/tree/84c5a9e11a9e58262599e3d772f5386924e02ca7) backend with PostgreSQL 17.12. A restricted profile inspected its real item and user tables. A temporary B-tree on `item.created_at` changed the synthetic latest-items plan from a sequential scan and sort to an index scan. Median execution time was 4.708 ms before and 0.007 ms after on 50,000 synthetic items. The index took 9.74 ms to build. This measures an isolated SQL experiment, not an application speedup.

Two authenticated list runs each returned 50 HTTP 200s with zero timeouts. The second run had p95 of 5.17 ms and p99 of 5.95 ms. [Reproduce the example](examples/day-15/README.md) or [inspect the acceptance evidence](evidence/day-15/README.md).

## Catch a regression

In **Baselines**, create a candidate from a completed result. Label the workload, dataset, environment and revision. Review and export it. Repeat under comparable conditions, load the baseline, choose the current result and evaluate a budget. Change the public workload ID whenever private inputs or endpoint semantics change. Review baselines before accepting them into CI.

Replay the recorded HTTP comparison offline after CLI setup.

```sh
./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/pass.json
./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/fail.json
```

The first command exits 0. The second deliberately exits 5 because the same p95 exceeds 1 ms. See [budget semantics](docs/PERFORMANCE_BUDGETS.md), [GitHub Actions integration](docs/CI_INTEGRATION.md) and the [working workflow](.github/workflows/performance.yml).

## Security and limits

Use [the local request contract](docs/SECURITY.md#inbound-management-contract) for direct calls. The app runs non-root with 2 CPUs, 1 GiB and 64 MiB temporary storage. The sandbox database has a separate one-CPU, 768 MiB limit. Check free space before generating data. The [verified controls](evidence/final-hardening/PERFORMANCE.md) used disposable local targets.

Use PostgreSQL 12+ with a [standalone reader](docs/DATABASE_INTEGRATION.md), an IPv4 DNS alias without underscores and verified TLS off loopback. Effective PUBLIC create or column write permissions can prevent connection. Partition families, inheritance and complex constraints or indexes can prevent accurate recreation. Never edit source tables for compatibility. For a host package called `app` use [checkout-root imports](docs/RUNTIME.md#integration) and the [independent example](evidence/final-hardening/HOST.md). Keep one backend worker.

Review [import limits](docs/API_IMPORT.md#when-an-operation-is-disabled). Use verified HTTPS for authentication. Custom CA upload is PostgreSQL-specific. HTTP custom CA upload, OAuth exchanges and multipart workloads are unsupported.

- Keep the unauthenticated dashboard on loopback and isolate container networks. One process shares up to five temporary profiles, one active external pool and eight dynamic HTTP origins. HTTP origins can resolve to [multiple IPv4 addresses](docs/API_BENCHMARKING.md), with one verified destination per run. PostgreSQL still requires one stable IPv4 answer.
- PostgreSQL is the only supported target database. SQLite stores local application metadata. Database-only workflows read catalogs and optional estimated plans. Only the private sandbox runs measured SQL experiments.
- Secrets are supplied at runtime. Do not put credentials in URLs, public IDs, descriptions, screenshots or issue reports. Up to five public collection templates can resume in the browser. Re-enter private headers, values and bodies after reload. Temporary server registrations disappear on restart. The operator environment is separate.
- No automatic OAuth login, Postman script execution, universal SDK or cross-process trace collection. See [networking and limitations](docs/EXTERNAL_INTEGRATION.md). Linux host-gateway and remote installations remain unverified.

## Troubleshooting and cleanup

| Symptom | Action |
| --- | --- |
| Port already allocated | Set `APP_PORT` and `POSTGRES_PORT` to free ports before starting. Update the browser URL and CLI service accordingly. |
| Permission denied under /app/app | Rebuild the hardened app image and check mount permissions. The non-root container needs readable source files. Clone with a standard 022 umask, keeping secrets separately restricted. |
| App unhealthy | Check `docker compose ps` and private local logs. Changing a password in .env does not rotate credentials in an existing volume. |
| Cannot reach a target | Container localhost refers to the container. Use a shared network alias or Docker Desktop host.docker.internal. Check DNS, CA trust, hostname and grants. |
| Profile changed or import rejected | Reload and reselect the profile. Use direct specification documents, remove unsupported references or configure the endpoint manually. |

Run `docker compose down` to stop and preserve volumes. Restart with `docker compose up --wait`. Only for a disposable project, `docker compose down --volumes` deletes its database and metadata volumes. Never remove unrelated projects or volumes.

## Development and license

Read the [architecture](docs/ARCHITECTURE.md), [testing guide](docs/TESTING.md), [Git workflow](docs/GIT.md) and [evidence log](evidence/LOG.md). [Report an issue](https://github.com/panda-510/QueryFlight/issues) with versions and a sanitized synthetic reproduction. Keep contributions focused and include regression tests.

This repository currently has no project license file. Obtain permission from the owner before reuse or redistribution. The external example has its own [MIT license](https://github.com/fastapi/full-stack-fastapi-template/blob/84c5a9e11a9e58262599e3d772f5386924e02ca7/LICENSE).
