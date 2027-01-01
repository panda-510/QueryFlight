# Test an index on synthetic data

Direct API callers must use [local action headers](SECURITY.md#inbound-management-contract), including `X-QueryFlight: 1` for POST and DELETE. The dashboard supplies them.

Use the local [sandbox setup](DATABASE_SANDBOX.md) and [data generator](SYNTHETIC_DATA.md). Keep the unauthenticated dashboard on loopback and use one application process.

1. Start a fresh local database-demo fixture with the documented environment. Verify and connect the external demo profile in Database Explorer.
2. In Performance Lab select app.sandbox_subjects, preview compatibility and create the isolated sandbox. Generate 1,000 uniform rows with seed 73. Older fixture volumes may lack region_id. Use a new isolated Compose project or another eligible column, preserving existing volumes.
3. Choose **Test an index**. The only verified dataset is selected by ID. Review its seed, row count and columns. Enter `SELECT id, label FROM sandbox_subjects WHERE region_id = 42` or send an eligible SELECT from SQL Analyzer. Never paste secrets. The Analyzer itself remains static.
4. Review candidates. Choose a suggestion or select a referenced table and enter up to three distinct comma-separated predicate, join or ordering keys. Run once, or cancel during the run. Compare both plans, sample spreads, block counts, construction cost and storage. Check rollback before continuing. Small tables may favor scans.
5. Delete the disposable sandbox from Performance Lab when finished.

## API and isolation

POST JSON to `/api/experiments/candidates` with sandbox_id, dataset_id and sql. POST the same fields plus table and columns (ordered array) to `/api/experiments`. Poll GET `/api/experiments/{id}` for state, phase, cleanup and the completed result. POST `/api/experiments/{id}/cancel` to interrupt. See local /docs for schemas. Use fixed-length bodies up to 32 KiB and SQL up to 8,000 bytes. An accepted job can fail validation asynchronously. Only the latest job is retained in memory.

The sandbox lifecycle permit excludes generation, clearing, deletion and concurrent experiments. The existing verified target checks service, ledger, database, ownership token, schema and triggers. Version, dataset ID, fingerprint and exact counts must match. Neither a source engine nor a connection string is an experiment input. External and managed plans remain estimate-only.

The positive SELECT parser binds literals and qualifies verified tables. It rejects multiple statements, unknown columns, calls outside supported aggregates, locks, casts and subqueries. Up to four suggestions rank equality, join equality, range and ordering keys. Leading matches in existing indexes or unique and primary keys are excluded. Manual choices undergo the same checks. This heuristic skips disjunctions and negated predicates and does not model sort direction or arbitrary expressions.

One sandbox transaction creates random NOLOGIN roles. The administrator grants the reader schema usage and SELECT, and temporarily transfers the target table to a separate index owner. The reader executes only regenerated parameterized EXPLAIN queries. The owner builds one ordinary B-tree with quoted metadata identifiers. The displayed qf_candidate is a portable label for the random name. Neither role can log in. The application always rolls back, including on cancellation and failure. A fresh connection checks the descriptor, catalog, counts and absence of the random index and roles. A cleanup error takes priority over cancellation. If verification fails, stop using the sandbox, check service health and identity, then inspect or recreate through the verified lifecycle. A disconnect rolls back uncommitted DDL. A process restart loses job status and cannot attest cleanup retrospectively.

Defaults include 1 CPU, 768 MiB RAM, 5 s statements, 1 s locks, 30 s experiment deadline and PostgreSQL transaction timeout. Cancellation signals PostgreSQL and checks between phases. Cleanup can outlast the deadline. Index preflight requires four times the table's total relation size plus 16 MiB within budget and available above the reserve. This is a soft allowance, not a filesystem quota.

## Interpreting results

One warm-up then three measured runs per side use identical parameters, role, transaction and settings. PostgreSQL EXPLAIN ANALYZE uses JSON, BUFFERS and TIMING OFF. Execution and planning times are independent medians. Nodes and shared blocks come from the median execution run. Build time uses a monotonic client clock. Size uses pg_relation_size. Only node summaries leave the service. Saved milliseconds equal baseline minus indexed median. Divide by baseline for percentage and divide baseline by indexed for speedup. Planning and block deltas are indexed minus baseline.

Missing, nonpositive or invalid samples give no ratio. Fewer than three samples or a spread larger than both the absolute median gap and 25% of baseline makes the result inconclusive. Otherwise require at least 10% and 0.1 ms in either direction to call improvement or regression. Smaller differences show no meaningful improvement. No planner forcing, cache resets or global tuning. Fixed order and warmed caches can favor the second run. Production load, data distribution, write amplification and long-term storage are outside this test.

## Reproduce the larger measurement

Use a disposable test project with the documented local environment. The three-column generation estimate needs a 3 GiB soft budget for this run only. Retain the 2 GiB free-space reserve.

```sh
DATASET_MIB=3072 docker compose -p qf10lab --profile test run --build --rm -e QF_INDEX_LARGE=1 test uv run --frozen pytest tests/test_sandbox.py -k index_experiment -qs --tb=short
```

The test generates a million qf_sales rows with identity bigint primary key, integer customer_id and integer amount, uniform seed 42. It runs `SELECT id, amount FROM public.qf_sales WHERE customer_id = 42`. See the [recorded measurements](../evidence/day-10-index.json) and [verification log](../evidence/LOG.md). The test compares the schema, original indexes, counts, distinct keys and aggregate row hash before and after. The source probe and database inventory must also match.
