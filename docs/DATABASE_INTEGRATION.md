# Database-only PostgreSQL integration

Use PostgreSQL 12+ with one stable IPv4 answer. The disposable Compose check exercised PostgreSQL 17.12 via `external-db` and a matching CA. Use a DNS-compatible alias such as `my-app-db` instead of underscores. In Docker, localhost is the container. A host gateway or remote development host requires a reachable interface, a certificate matching the exact name, and trusted CA with verify-full. A public CA certificate is sufficient for private trust. Never upload a private key. Arbitrary remote networks are unverified.

Use a standalone role without inherited memberships. Check effective PUBLIC grants and column-level write grants as well as table privileges. If PUBLIC can create objects, ask the database owner for a separate restricted development schema. Never change a shared installation to pass a check. Metadata visibility does not imply eligibility. External plans and sandbox recreation reject partition and inheritance families. Use ordinary, independent test tables. Name SQL ordering and grouping columns explicitly. Unsupported JSONB, arrays, enums, CHECKs, GIN, INCLUDE and partial referential actions must not be stripped from a real schema to simulate compatibility.

Start with [Connect database](EXTERNAL_INTEGRATION.md#connect-postgresql) for browser setup. The original environment profile remains optional. It works without changes to the target application's source and does not provide HTTP-to-SQL attribution, ORM source tracing or runtime N+1 detection. The managed synthetic shop and Day 1–6 workflows remain available separately.

## Supported profile

- PostgreSQL 12 or newer.
- Up to five in-process development profiles with credential-free browser reconnect details and one optional operator profile. One active selection per process, labelled `development` or `test`.
- One to eight explicitly permitted lowercase schema names.
- A standalone, dedicated login with no role memberships and no superuser, database creation, role creation, replication or row-security bypass privilege.
- `USAGE` on each permitted schema and `SELECT` on each visible table, partitioned table, view and materialized view in those schemas. The login must have no write, truncate, trigger or schema-create privilege there.
- Local loopback connections may use local TLS settings. Non-loopback hosts require `sslmode=verify-full` and a trusted CA where needed. There is no insecure remote fallback.

QueryFlight does not create a role, grant permissions, alter the target database, discover databases, accept arbitrary connection strings, or expose a database proxy. The operator is responsible for choosing an authorized development/test database and configuring the dedicated credentials.

## Optional operator environment setup

Add the following placeholders/settings to the repository-root `.env` (which is gitignored), then restart the app. Never put real values in `.env.example`, browser storage, screenshots, source control or evidence files.

```dotenv
EXTERNAL_DATABASE__NAME=Sample application dev
EXTERNAL_DATABASE__ENVIRONMENT=development
EXTERNAL_DATABASE__HOST=127.0.0.1
EXTERNAL_DATABASE__PORT=5432
EXTERNAL_DATABASE__DATABASE=sample_development
EXTERNAL_DATABASE__USERNAME=queryflight_reader
EXTERNAL_DATABASE__PASSWORD=replace-with-a-local-secret
EXTERNAL_DATABASE__SCHEMAS=app
EXTERNAL_DATABASE__ALLOW_ESTIMATED_PLANS=false
EXTERNAL_DATABASE__SSLMODE=verify-full
# Set this only when the server's CA is not in the system trust store:
# EXTERNAL_DATABASE__SSLROOTCERT=/absolute/path/to/approved-ca.pem
```

For a database container on the same Compose network, use its service hostname rather than `127.0.0.1`. For a host database accessed from Docker Desktop, use the platform's host gateway name and ensure its certificate SAN matches the configured hostname. A remote profile must verify the full certificate chain and hostname.

For a permitted local development database, enable estimated planning separately with `EXTERNAL_DATABASE__ALLOW_ESTIMATED_PLANS=true` only after reviewing the limitations below. This flag authorizes the external estimated-plan path; it does not enable arbitrary SQL or execution.

## Restricted login example

Have the target database owner create and manage an appropriately restricted login outside QueryFlight. For example, substitute the actual database and schema and provide the password through the database owner's local secure process:

```sql
CREATE ROLE queryflight_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
  NOINHERIT NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE sample_development TO queryflight_reader;
GRANT USAGE ON SCHEMA app TO queryflight_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO queryflight_reader;
```

In an authorized development database use `\password queryflight_reader` in psql to set the password interactively. Grant only the intended relations in shared schemas. Check effective PUBLIC privileges with the database owner before testing. Never edit source defaults for sandbox compatibility.

The role must not inherit any other roles. QueryFlight verifies its connected database, PostgreSQL version, effective read-only session, role privileges, memberships, schema grants and relation grants before enabling operations. It fails closed if a required property cannot be verified. The exact grants needed may vary with the target's schema ownership and default privileges; QueryFlight will not modify them.

## Explore and analyze

1. Open **Database** and select **Test connection**. This opens and disposes a temporary verification engine.
2. Select **Connect** to activate the configured profile. The profile name, database name, PostgreSQL version and read-only status are shown; password and connection URL are not returned.
3. Choose a permitted schema. Table summaries are paginated. Select a table to load column types/nullability/default presence, key participation, primary/foreign/unique constraints and indexes. Only catalog metadata is read; application records are not fetched.
4. In **SQL Analyzer**, choose the external database context and use **Analyze with schema** for conservative catalog-backed observations. Static analysis remains available without a database profile.
5. For a trusted development database only, explicitly enable estimated plans and ask for a plan. Supported statements are a bounded positive-allowlist `SELECT` subset over permitted base tables. QueryFlight uses `EXPLAIN (FORMAT JSON)` without `ANALYZE`, binds literals and labels cost/row values as estimates. Unsupported objects and unsafe contexts fail closed.
6. Choose **Disconnect** when finished. The engine is also disposed during app shutdown.

## Safety and resource limits

Browser passwords are held in server memory. Operator credentials use environment-backed settings. API errors are generic and do not include connection strings or submitted database errors. Connections use a bounded pool, no overflow, non-queueing operation slots, connection timeouts, per-transaction read-only mode, statement and lock timeouts, and a constrained search path. The active profile is process-local and not persisted. Target catalogs are read through fixed parameterized SQL within the allowlist. Metadata pages cap at 50 relations; at most 8 schemas are configured; table details are capped at 256 columns, constraints and indexes and report when truncated. Schema analysis limits relation references and catalog lookups. Estimated plans have the existing Day 6 SQL/AST/response/tree bounds.

The optional `database-demo` Compose profile uses synthetic data in a separate PostgreSQL service, a dedicated restricted login and a self-signed TLS certificate. Its private key is mounted only into the fixture database; the app receives the public certificate as a read-only CA file. The independent `test` profile targets only the disposable `queryflight_test` service.

## Limitations and troubleshooting

- One active configured profile is held in process memory. Multiple application workers do not share connection state; the supported local Compose deployment uses one app process.
- Only PostgreSQL is supported. This is not a production integration, general-purpose SQL runner, database admin tool or application-data browser.
- Relation row counts are planner statistics and can be unavailable or stale; QueryFlight never runs `COUNT(*)` to replace them and does not issue `ANALYZE` against the target.
- Metadata reports the first bounded result set and indicates when a table's detail caps are reached. Table browsing is limited to offsets through 10,000.
- Schema observations are conservative. CTEs, subqueries, unknown aliases, large schemas and ambiguous column/table scopes can produce insufficient-context results. An existing index does not guarantee selection.
- Estimated plans report planner costs and estimated rows, not execution time, actual rows, buffers, loops, cache behavior or savings. No `EXPLAIN ANALYZE` is performed.
- Local QueryFlight has no authentication. Bind its UI to trusted local access; do not expose it publicly.

If verification fails, check the target host/port from the app container's network, database and schema names, role membership/privileges, server TLS certificate/hostname and configured CA path. Review local server configuration without copying passwords or connection URLs into issue reports.

[Day 15 measurements](../evidence/day-15/README.md) cover a prepared automated browser run. Human setup time remains unverified.

Day 8's separate disposable PostgreSQL schema target and source/target boundary are documented in [DATABASE_SANDBOX.md](DATABASE_SANDBOX.md). Sandbox recreation consumes only this profile's allowlisted catalog metadata and never source rows.

### Stale browser tabs

The dashboard binds metadata, schema analysis, estimated planning and sandbox table lists to the generation displayed when selecting a profile. These requests carry `X-Profile-Generation`. Sandbox previews and creation carry the generation in JSON. Browser-managed profiles require a matching value. Existing operator clients may omit it for the environment profile. On HTTP 409 after a switch or reconnect, reload and reselect the intended database before retrying. The generation is a process-local consistency check, not an authentication token.

## Reading index observations

Use **Analyze with schema** for a single ordinary table. Up to 64 indexes are considered for matching definitions. The check compares key order, operator classes, collations, sort flags and tablespace on ordinary valid, live, ready non-unique B-trees without expressions, predicates, included columns, constraint bindings, special index roles or custom storage options. It cannot establish operational redundancy. Inspect dependencies and usage. No index is dropped. Up to 16 validated single-column foreign keys may be flagged for workload review when no leading B-tree key is visible and metadata is uncomplicated.

**Get estimated PostgreSQL plan** still requires an active, explicitly authorized profile. A simple single-table equality with a filtered sequential scan may prompt a sandbox trial if there are at least 10,000 estimated table rows, estimated output is positive and at most 1%, and no leading key or ambiguous index is found. The comparison uses root output for Gather, since worker estimates do not describe the full result. This heuristic excludes joins, aggregates, limits, ordering and compound predicates. Statistics can be stale. No expected savings are inferred. Never run suggested changes automatically on a source.
