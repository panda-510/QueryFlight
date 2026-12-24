# Day 15 acceptance and feature freeze

The pinned [external application](../../examples/day-15/README.md) is the MIT-licensed Full Stack FastAPI Template 0.12.0 backend. Its API, migrations, user authentication, CRUD and SQL were unchanged. The small seeded dataset and derived Postman collection are acceptance inputs. No customer systems were used. [Machine-readable environment and outcomes](acceptance.json).

## Acceptance matrix

| Check | Evidence and scope | Result |
| --- | --- | --- |
| Clean install | Remote clone of 77d66a9 in a private directory, Compose app, db and sandbox-db healthy, PostgreSQL and SQLite ready, shop-v1 summary 12/8/16/32, five orders returned, CLI 0.1.0 and restart | Passed |
| External database | Separate Compose project, TLS hostname inventory, custom port 5544, standalone read-only role, invalid password 409, verified connection 200, edit, reconnect, remove | Passed |
| SQL | [QF001, fingerprint and schema observation](analysis.json), [estimated plan](estimated.json) with Limit, Sort and sequential scan. DELETE rejected with HTTP 422. No source query execution | Passed |
| Sandbox | [Compatibility](schema.json), [51,000 generated rows](sandbox.json), incorrect UUID deletion 404 with active identity intact, [index and rollback](experiment.json), verified deletion | Passed |
| Source preservation | [Before and after](source.json) with matching schema, all three table digests and counts and all four index definitions | Passed |
| API import | [23 actual operations](imports.json). Six supported, 17 unsupported. Selected Health Check. Derived Postman templates exercised list, detail and create preview. Grant revoked | Passed for supported subset |
| HTTP | [List baseline](http-baseline.json), [current](http-current.json) and [detail](detail.json). Authentication, path, query, header, status, error and timeout accounting. JSON write preview disabled Start until confirmed. No mutation sent | Passed |
| Full instrumentation | [Independent ASGI request](trace.json) returned 200 with three correlated successful cursor executions. In-process listener and middleware only | Passed for this stack |
| Regression | Same [baseline](baseline.json) and [current](current.json) evaluated in the browser and CLI. Identical metric objects. [Pass](pass-final.json) exit 0 and [fail](fail-final.json) exit 5. [Pass summary](pass.md) and [failure diagnostic](fail.md) | Passed |
| Security | Role, read-only transactions, pinning, stale tabs, TLS trust, host mismatch, ownership, bounded imports, revocation, credential clearing and write confirmation covered across the independent run and existing suites | Passed within trusted-local scope |
| Portability | Docker Desktop host routing and two Compose projects on macOS arm64 verified. Native Linux host-gateway, remote deployments, Windows and other frameworks untested | Limited |

## Installation and onboarding clock

[All recorded attempts](onboarding.json) use monotonic elapsed seconds. Apple M4, macOS 27.0.1 arm64, 16 GiB, Docker 29.5.3 with 10 CPUs and 8,321,515,520 bytes, Compose 5.1.4, PostgreSQL 17.12. Docker images, package caches and browser tooling were present. No checkout dependencies or existing project volumes were reused. Image transfer and build are measured together. This is not a cold-network install.

The first develop clone took 6.205 s and build 16.753 s. Startup failed after 1.185 s because 5433 was occupied. A port override exposed a second failure after 5.545 s. The original 077 checkout permissions blocked the non-root container. A fresh 022 checkout with private 0600 configuration succeeded. An upstream initialization attempt used an unsupported environment value and failed after 1.889 s. The first lab selector timed out before selection. The initial schema preview rejected unconstrained varchar. Each issue was resolved and retained in the record.

The corrected run used these commands with a new project, free ports and secrets generated as in [Setup](../../README.md#setup). The branch was pinned to 77d66a952f7d67cc7c9db5ab14f49ca9150a9a19 at checkout. Later evidence and documentation commits do not change the tested runtime.

```sh
umask 022
git clone --branch feature/day-15-independent-acceptance --single-branch https://github.com/panda-510/QueryFlight.git clean3
cd clean3
export COMPOSE_PROJECT_NAME=qf15release APP_PORT=8094 POSTGRES_PORT=5494 QF_SERVICE=http://127.0.0.1:8094
# Create .env with four private random values using the quickstart.
docker compose build
docker compose up --build --wait --wait-timeout 180
(cd backend && uv sync --frozen)
./queryflight --version
./queryflight status
curl -fsS "$QF_SERVICE/api/demo/orders?limit=5"
docker compose down
docker compose up --wait --wait-timeout 180
./queryflight status
```

| Corrected checkout stage | Seconds |
| --- | ---: |
| Clone | 3.182 |
| Image build with caches | 1.783 |
| Compose startup including build recheck | 10.423 |
| CLI environment sync | 0.155 |
| Sum through CLI sync | 15.543 |
| Shutdown / restart | 1.182 / 9.726 |
| Separate upstream dependency sync / PostgreSQL startup | 3.039 / 2.758 |
| Successful migrations and seed / API start through health | 1.681 / 1.097 |

These are individual command durations. The total excludes manual setup, operator decisions, upstream checkout, credential preparation, test development and retries. The independent service used Python 3.14.2. See [reproduction instructions](../../examples/day-15/README.md).

**Ready-to-integrate timing** began with Chromium open, the two services healthy, grants empty, the network attached and login, CA and inputs prepared. Playwright measured navigation through invalid credential rejection at 0.515 s, connected metadata at 0.806 s, replacement at 1.353 s, first schema analysis at 2.253 s and estimated plan at 2.340 s. API navigation started at 2.401 s. Authorization finished at 2.736 s, direct OpenAPI selection at 3.004 s and Postman selection at 3.255 s. This API setup took 0.854 s including authorization. First successful exported list benchmark at 4.245 s, second at 5.422 s. Both gates, detail calls, write preview and revocation completed by 7.410 s. Sandbox generation and instrumentation were separate. Automation cleared the five-minute target under those conditions. Human onboarding under five minutes remains unverified.

## Measurements and boundaries

The PostgreSQL operator recorded schema-only pg_dump for public without ownership or privileges, excluding backslash nonce controls. For each table the operator hashed LF-joined row_to_json text in primary-key order, and compared counts and ordered pg_indexes definitions. The 11 users, 1,000 items and one migration row matched after testing. This external check read synthetic source rows outside QueryFlight. No row dump was retained. Random UUIDs, timestamps and hashes mean new installations will have different digests. Compare within each run.

The SQL experiment used the administrator list ordering with a narrowed projection. Seed 73 produced 1,000 users and 50,000 items. The same SELECT ran with one warm-up and three measured EXPLAIN ANALYZE trials per condition, timing off, buffers enabled, on the private sandbox. Median execution went from 4.708 ms (5.049, 4.708, 4.376) to 0.007 ms (0.008, 0.006, 0.007). The temporary created_at B-tree occupied 376,832 bytes and took 9.741 ms to build. The index scan replaced the sort and sequential scan. Fixed trial order, warm caches and tied timestamps limit interpretation. No source index was added or HTTP speedup inferred.

| Authenticated GET /api/v1/items/ | Seconds | HTTP 200 | Errors / timeouts | Requests/s | p50 ms | p90 ms | p95 ms | p99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0.08259 | 50 | 0 / 0 | 605.37 | 3.038 | 4.093 | 4.265 | 4.449 |
| Current | 0.09317 | 50 | 0 / 0 | 536.66 | 3.365 | 4.906 | 5.167 | 5.949 |

Both runs used the same owner, offset 0, limit 20, concurrency 2, three warm-ups, five-second request timeout, 60-second overall limit and no rate cap. Nearest-rank percentiles exclude warm-ups. The 5,000 ms and 1 ms p95 limits deliberately demonstrate gate behavior with the same measured data and 0% error ceiling. This is not evidence of a release regression, a production latency guarantee or sustained load capacity.

## Screenshots

| Workflow | Desktop | Mobile |
| --- | --- | --- |
| Database | [1440](database-1440.png) | [390](database-390.png) |
| Index experiment | [1440](experiment-1440.png) | [390](experiment-390.png) |
| HTTP benchmark | [1440](benchmark-1440.png) | [390](benchmark-390.png) |
| Strict budget rejection | [1440](budget-1440.png) | [390](budget-390.png) |

## Verification and freeze

Compose pytest passed 410 with three opt-in large-data checkpoints skipped. Playwright passed 47 with the shared PostgreSQL lifecycle run once across both widths. Ruff lint and format, ESLint, type checks, production build, local healthy gate and deliberate HTTP and SQL failure controls passed. No integration credentials are part of the artifacts. The original screenshots and benchmark history remain separate.

Feature and interface scope freezes at the tested PostgreSQL, API, instrumentation, sandbox and regression capabilities. No unresolved functional acceptance blocker was found after the varchar correction. Known non-blocking issues include the Vite chunk advisory, TestClient deprecation warning and restrictive checkout permissions. No project license was found. The owner must decide licensing before advertising reuse rights. No OAuth acquisition, application redirection, multi-process service, additional SDKs, database engines or hosted deployment were added. See [roadmap](../../docs/PLAN.md) and [verification log](../LOG.md).
