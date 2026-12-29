# Day 8 — isolated PostgreSQL schema sandbox

Direct API callers must use [local action headers](SECURITY.md#inbound-management-contract), including `X-QueryFlight: 1` for POST and DELETE. The dashboard supplies them.

## Purpose and boundary

The Performance Lab recreates a supported subset of source catalog metadata in a separate disposable PostgreSQL database. It copies no application records, executes no source DDL, and does not run query benchmarks. The source can be the fixed managed demo or the already configured and explicitly connected Day 7 PostgreSQL profile. Browser requests can select a source context/schema/table set, but cannot provide a database destination, URL, host, credentials, SQL or Docker command.

The sandbox foundation is for later local experiments. Synthetic records, index experiments, scalability runs, `EXPLAIN ANALYZE` or measured performance comparisons are not part of Day 8. Day 9 may add deterministic synthetic data only after an independently bounded workflow is implemented and verified.

## Services and credentials

Compose runs one `sandbox-db` PostgreSQL 17 service with a dedicated database, role, password, instance token, and `sandbox-data` volume. It joins only the `sandbox-private` internal network and publishes no database port. The app and disposable test service can reach that network; no Docker socket is mounted and no privileged container is used. Sandbox database controls are:

| Control | Enforced value |
|---|---:|
| PostgreSQL CPU / memory | 1 CPU / 768 MiB container memory |
| `shared_buffers` / `work_mem` | 128 MiB / 4 MiB |
| PostgreSQL connections | 20 maximum |
| `temp_file_limit` | 64 MiB per PostgreSQL process |
| Idle open transaction | 10 seconds |
| Sandbox databases active | One per manager/process; names are generated |
| Concurrent manager database operations | Four per app process; one create/delete lifecycle at a time |
| Connections per operation engine | One pooled connection, no overflow, one-second pool wait |
| Connect / statement / lock timeout | 3 seconds / at most 5 seconds / at most 1 second |
| Create elapsed budget | 60 seconds, checked before each DDL statement |
| Selected tables / table columns | At most 20 / 64 |
| Total constraints / indexes | At most 100 / 100 |
| Serialized schema representation | At most 128 KiB |

Values are validated settings with bounded ranges in `SandboxSettings`; the Compose service uses the defaults shown. PostgreSQL's connection/temp-file limits and Compose CPU/memory limits are enforced by their respective runtimes. Schema, statement and operation caps are enforced by QueryFlight. **The persistent PostgreSQL volume has no hard disk quota.** One active sandbox and an empty-schema workflow keep normal use small, but disk capacity is an operator responsibility; no storage quota is claimed.

Sandbox credentials must be separate from the managed demo, plan and external-source credentials. They are read only by the server process from `.env`; the browser only receives lifecycle status and generated resource metadata. The service verifies its fixed database/role and private instance identity before mutation. The persistent ledger stores generated sandbox UUID/name and a hash of the instance token. Each sandbox database stores the UUID and instance token needed to verify its identity before normal inspection/deletion. Errors returned to the client are sanitized.

The fixed sandbox admin role is a PostgreSQL superuser *inside the dedicated sandbox service* because it must create/drop experiment databases. This credential must remain private to the application and local operator. It has no access path to the source PostgreSQL service; the sandbox network contains no source database. The sandbox host/database/role are fixed by validated configuration, not request data. These are local single-user trust boundaries, not tenant isolation for a hosted multi-user service.

## Source and target isolation

The schema extractor receives a source SQLAlchemy connection and only runs fixed, parameterized `pg_catalog` queries in a read-only transaction. It never uses `SELECT` against source application tables, `COUNT(*)`, `pg_dump`, or source-provided SQL. External sources pass Day 7 profile verification and schema allowlisting. A generation check rejects metadata responses if the selected source profile changes during the request.

The sandbox manager receives structured metadata, not the source connection. It creates an engine only for the fixed sandbox service, verifies the control-service identity, writes an ownership-ledger row and generates a database named `qf_sbx_<random UUID hex>`. It creates that database from `template0`, commits the per-database identity separately so application DDL rollback preserves it, and runs DDL only on the verified target connection. DDL statements are composed with PostgreSQL identifier quoting; accepted data types are strict built-in allowlist strings. `ready` is written only after actual target catalog comparison succeeds and all recreated application tables are confirmed empty.

Creation/deletion use one lifecycle semaphore. All sandbox database operations have a four-operation process-local cap. Database creation uses a separate autocommit connection because PostgreSQL forbids `CREATE DATABASE` in a transaction; table/schema/constraint/index recreation is transactional. If later creation steps fail, the manager attempts ownership-checked cleanup and retains a sanitized failed ledger record if cleanup is not confirmed.

Deletion requires the matching ledger UUID, generated database name, instance-token hash and, when the database exists, matching internal database identity. It terminates connections only to that exact generated database and issues a quoted `DROP DATABASE` for that one identifier. If ownership cannot be verified, deletion is refused. Repeating a confirmed deletion is safe. Never use Docker-wide or wildcard cleanup.

## Schema compatibility contract

Supported relations are ordinary PostgreSQL base tables in one permitted schema. Supported scalar types are `smallint`, `integer`, `bigint`, `boolean`, `text`, `character varying` with or without a supported length (generated values remain capped at 64 characters), bounded `numeric(p,s)`, `real`, `double precision`, `date`, `timestamp without time zone`, `timestamp with time zone`, `uuid` and `bytea`. Column order/name/nullability and `GENERATED ALWAYS/BY DEFAULT AS IDENTITY` are retained. Validated primary keys, unique constraints, supported same-schema foreign keys, and ordinary valid btree indexes on named columns are recreated. Constraint-backed indexes are not recreated twice. All selected tables are created before foreign keys, so supported cycles are safe. Referenced tables must be explicitly selected and within the same permitted schema.

On the tested PostgreSQL catalogs, a non-null SMALLSERIAL, SERIAL or BIGSERIAL with the built-in nextval pattern and an owned sequence becomes a fresh sandbox BY DEFAULT identity. Source sequence state, options and default literals are never imported. Recognized NOW() and CURRENT_TIMESTAMP timestamp defaults and a limited set of simple built-in constants are omitted. Review the per-column notices. Synthetic generation supplies explicit values. This does not reproduce application insert behaviour.

Classification reads bounded internal catalog tags and built-in identifiers. It never deparses or evaluates source expressions. Internal representations vary by server version. Unknown shapes, unrelated sequences, arbitrary functions, arithmetic and foreign keys with SET DEFAULT fail closed. Target verification rejects unexpected defaults even if the source classifier would accept them. Review compatibility without changing the source.

Unsupported features include non-ordinary relations (including partitioned tables, views, materialized views and foreign tables), custom types/domains, generated columns, unrecognized defaults or expressions, check/exclusion constraints, unsupported/unvalidated or cross-schema foreign keys, RLS, triggers, partial/expression indexes, non-btree/invalid indexes, non-default operator classes or collations, included columns, nondefault ordering/null semantics, and unsupported schema/table bounds. The report identifies unsupported objects and missing table dependencies. Creation is refused when any selected object is unsupported or a selected table has an unselected dependency; it does not silently drop an unsupported constraint or present an inexact result as a full clone.

The extracted contract intentionally excludes owners/grants, ACLs, sequences except identity behavior, collations, comments, storage parameters, policies, triggers, functions, procedures, views, extensions, data, and arbitrary defaults. This is a small safe subset, not a database replica.

## Lifecycle and API

Routes under `/api/sandbox` expose fixed source/table metadata, compatibility preview, create, status/detail, and delete. The create input is strict and extra fields are rejected. Current states are `not_created`, `creating`, `ready`, `failed`, `deleting`, `deleted`, and `unavailable`; there is no background worker. A local browser should stay at `127.0.0.1`; authentication is not implemented.

If app shutdown or a network interruption occurs, the persistent service ledger retains its last state. On restart, check `/api/sandbox/status`; a failed/creating owned resource can be cleaned only after the manager verifies ownership. If the target database is missing, the ledger can be marked deleted safely. If the database exists but its internal identity is absent or mismatched, the API refuses deletion. Operator recovery then requires inspecting the private `qf_control.sandboxes` ledger, verifying the exact UUID/name/token-hash against the active service identity, and reviewing PostgreSQL catalogs before any manual action. Do not drop by prefix or choose a database based only on a name. This app has no automatic orphan sweeper.

## Local setup and demonstration

1. Set unique, random `SANDBOX_ADMIN_PASSWORD` and `SANDBOX_INSTANCE_TOKEN` values in ignored `.env`; see [.env.example](../.env.example). Keep file permissions private. Never paste the values into the browser or evidence.
2. Start the default local stack: `docker compose up --build --wait`. Confirm the app and `sandbox-db` healthchecks pass.
3. Open `http://127.0.0.1:8000/lab`, choose the managed demo or connect a separately configured Day 7 synthetic/external profile in Database Explorer.
4. Select an allowlisted schema and ordinary tables, review compatibility/dependencies, then explicitly create the sandbox.
5. Compare the verified columns, constraints and indexes with the displayed report. The lab confirms every recreated application table is empty; it does not expose record browsing.
6. Delete the displayed generated sandbox identity and confirm. Source tables and records remain available.

The reproducible integration test uses only the disposable `queryflight_test` database and dedicated `sandbox-db`: `docker compose --profile test run --build --rm test uv run --frozen pytest -q tests/test_sandbox.py`. The browser integration uses the synthetic TLS-backed `database-demo` fixture. Both are local synthetic fixtures; no employer or production connection is used.

## Evidence and remaining limitations

See [evidence/LOG.md](../evidence/LOG.md) for actual test counts, source-before/after verification, browser screenshots, review/publication status and observed CI. Current deployment is one local app process with one active sandbox, no authentication, no hard storage quota and no multi-user/multi-process guarantees. The lab does not provide data generation or measured performance results. External Codex review is not claimed unless an actual response is recorded.

A failed create still reports an error when verified cleanup succeeds. The ledger then stays deleted and another create can proceed. If interrupted before the marker commits, or if the marker differs, retain the resource and follow the operator recovery steps above. Never reconstruct a marker from a database name. Day 9 must address storage consumption and interrupted generation recovery before generating data.

## Day 9 update

[Deterministic synthetic data](SYNTHETIC_DATA.md) extends the Day 8 empty sandbox with verified generation, polling, cancellation and confirmed clear. Existing legacy sandboxes require recreation. The single-process worker uses soft disk limits and one transaction. See the [verification record](../evidence/LOG.md).

## Troubleshooting a stale compatibility preview

If ordinary serial IDs and a timestamp default all show “Arbitrary defaults and expressions are not replayed”, leave the source unchanged. Check the browser's actual port and compare the running app with the checkout. A clean Git worktree does not update a running container. Use the project, Compose files and private environment that originally started the listener.

```sh
docker ps --format '{{.Names}} {{.Image}} {{.Ports}}'
docker compose ps
docker compose exec -T app sha256sum /app/app/sandbox.py
shasum -a 256 backend/app/sandbox.py
```

Only if the intended app is stale, finish jobs and export any in-memory results first. Have the authorized reader login and trusted public CA available for reconnection. From the original Compose project with the same settings run `docker compose up -d --no-deps --build --wait app`. This replaces the app process. It clears in-memory connections, traces and jobs while leaving database volumes in place. Refresh the browser and reconnect explicitly. Verify the active profile, read-only state and schema before previewing again. Never apply source DDL to resolve a compatibility message.
