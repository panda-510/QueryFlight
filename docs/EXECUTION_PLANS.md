# Estimated PostgreSQL plans

Direct API callers must use [local action headers](SECURITY.md#inbound-management-contract), including `X-QueryFlight: 1` for POST and DELETE. The dashboard supplies them.

## User flow

On **SQL Analyzer**, choose **Get estimated PostgreSQL plan** to reveal the separate managed-demo form. Static SQL analysis still parses only. It does not contact PostgreSQL. The explicit **Get estimated plan** action sends one query to `POST /api/plans/explain` and returns PostgreSQL's JSON plan tree.

The endpoint is fixed to the local synthetic `managed_demo`; callers cannot choose a URL, database, schema, role, settings override or table name outside the allowlist. The current positive allowlist accepts one bounded `SELECT` on `public.products`, `public.customers`, `public.orders`, `public.order_items` and `public.plan_products`. Supported expressions are simple identifiers, projections, ordinary joins, boolean/comparison filters, grouping, ordering, bounded literal `LIMIT`/`OFFSET`, and `COUNT`, `SUM`, `AVG`, `MIN` or `MAX`. It rejects writes, multiple statements, CTEs, subqueries, locking, foreign schemas, arbitrary functions, casts and unresolved placeholders. Use synthetic literals in the demo; captured placeholders have no bound values available.

Validated SQL is rendered from the parsed AST, table names are qualified to `public`, and literal values are bound separately through psycopg. The API requests exactly `EXPLAIN (FORMAT JSON, COSTS TRUE, VERBOSE FALSE, SETTINGS FALSE)`. It never requests `ANALYZE`, so the submitted statement is planned but not executed. PostgreSQL may include bound constants in plan conditions; response expressions redact quoted strings, numbers and boolean/null keywords before returning them. Query text and raw database errors are not returned.

## Managed data and access

The fixed `shop-v1` fixture retains the existing shop data and adds 500 deterministic `plan_products` rows with an indexed `category` column and primary-key `id`. The examples demonstrate actual scan, index, join, sort and aggregate choices observed from PostgreSQL. PostgreSQL statistics and configuration decide the chosen plan; examples do not force planner settings.

Trusted local bootstrap provisions a dedicated `queryflight_plan` login, resets it to non-superuser/no-create/no-replication/no-bypass-RLS attributes, grants `USAGE` on `public` and `SELECT` on only the five managed tables, fixes its `search_path`, and sets default transactions read-only. Plan connections also set default read-only mode, a transaction-level read-only guard, explicit `search_path`, a 2-second statement timeout, a 250 ms lock timeout and a pool capped to active-request concurrency. Configure `PLAN_DB_USER` and `PLAN_DB_PASSWORD` separately from the administrator credentials. The password remains server-side and is not built into the frontend. Use only a disposable local demo database; never configure a production target.

## Bounds and response

Default limits are 8,000 SQL UTF-8 bytes, 2-second statement timeout, 250 ms lock timeout, two concurrent requests without queueing, 256 KiB plan JSON, 128 plan nodes, 16 levels and 20 findings. Input allows at most four table references, 256 AST nodes, 32 values in an `IN` list, 256 characters per literal, and integer `LIMIT`/`OFFSET` from 0 through 10,000. `PlanLimits` bounds configurable values; malformed plan shapes, exceeding node/depth/byte limits and busy capacity return explicit sanitized errors.

The typed tree preserves child relationships, extracts planner node type/cost/estimated rows and relevant conditions, and retains unknown future PostgreSQL node types and their children. Rules are deterministic, versioned, informational/conservative observations. Findings link to the plan nodes supporting them and disclose missing evidence.

## Interpretation and limitations

Every result says **Estimated**. `Startup Cost`/`Total Cost` are PostgreSQL planner cost units; they are not milliseconds, elapsed time, wall-clock budgets or measurements. `Plan Rows` are planner estimates, not returned rows. Parent and child costs are inclusive and must not be added. The result does not contain actual loops, buffers, disk spills, cache state, CPU time, returned rows, savings, index benefit or proof that an operation is inefficient. Planner choice depends on statistics, settings, version, fixture size and current state. The rules are not a general optimizer or guarantee.

This is a fixed-schema demonstration, not a general-purpose SQL execution endpoint. Its AST allowlist and database role are defense layers for the local synthetic lab, not authorization to analyze arbitrary or production databases. The role is shared by the configured database server; bootstrap creates/updates it as part of local initialization. Use fresh or disposable test volumes for privilege tests. The SQL input is processed on the local app and PostgreSQL; no runtime AI or external database service is involved.
