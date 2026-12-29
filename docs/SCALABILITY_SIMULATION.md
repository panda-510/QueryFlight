# Scale Lab

Direct API callers must use [local action headers](SECURITY.md#inbound-management-contract), including `X-QueryFlight: 1` for POST and DELETE. The dashboard supplies them.

Measure a single eligible SELECT against independently reproducible synthetic datasets on local PostgreSQL. Results describe this machine and workload only. No source application rows, runtime AI or network services are required.

## Run the guided demo

1. Follow [sandbox setup](DATABASE_SANDBOX.md) with the database-demo profile on loopback. Connect the TLS fixture and create a sandbox for app.sandbox_subjects in Performance Lab. Use a fresh disposable fixture if the existing one predates region_id. Preserve existing volumes.
2. Open Scale Lab at /scale-lab or send a SELECT from SQL Analyzer. Use `SELECT id, label FROM sandbox_subjects WHERE region_id = 42`. Edit literals directly to configure parameters. Use synthetic values only.
3. Choose 1,000 and 10,000 primary rows. Each other table has an explicit editable count at each scale, initially 100. Set seed 42, uniform distribution, one warm-up and three measured repetitions. Leave keys empty for baseline only, or choose region_id for an indexed comparison. A baseline preview also offers eligible suggestions.
4. Preview the complete workload. Review per-table counts, execution count including result checks, storage allowance, available space and deadlines. A multi-table dataset cannot use a million primary rows because all tables together must fit the limit.
5. If a verified dataset exists, review the displayed IDs and counts and explicitly authorize its replacement. The old dataset is **removed** when clearing commits. Each verified dataset is replaced before the next scale. The final generated dataset remains in the sandbox.
6. Start once. Keep this tab open to follow progress or cancel. Inspect completed scales, compare the charts and table, and export JSON before another run replaces the result. Delete the disposable sandbox through Performance Lab when finished.

## Execution and safeguards

One process retains one pending preview and one latest run. The simulation holds the existing lifecycle permit for the entire sequence. The Day 9 and Day 10 workers expose synchronous internal steps for use under that permit. Each target connection still uses the sandbox operation slots and rechecks server identity, ownership token, database, schema fingerprint and triggers. Standalone creation, deletion, generation, clearing and index experiments cannot interleave.

Preview binds the existing [SELECT and B-tree allowlists](INDEX_EXPERIMENTS.md) to verified metadata. It checks types with non-executing EXPLAIN under a rollback-only restricted reader. Start consumes the server-held preview and requires the precise replacement UUID. It recomputes eligibility, all generation plans, environment and storage before clearing. Every subsequent scale verifies the previous identity and checks storage again. Generation uses [qf-1](SYNTHETIC_DATA.md), atomic COPY, constraints, counts, ANALYZE and durable ready state. Counts are checked again on a fresh connection. Seed, distribution, schema, generator, parameterized query, literal bindings, candidate, server settings and repetitions stay fixed. Relational keys can depend on parent counts. Do not assume nested prefixes or uniform output selectivity.

Baseline-only trials use a restricted NOLOGIN reader and never build an index. Paired trials use the Day 10 transaction with a separate index owner. Both use JSON EXPLAIN ANALYZE with buffers and node timing disabled. For each side an extra untimed restricted SELECT compares output count and the sum of 64-bit hashes of JSON rows, ignoring order and retaining multiplicity. This is a probabilistic equality check with possible collisions. Unstable ordering with LIMIT or floating-point differences can fail the check. Output rows describe the SELECT result, including aggregation where applicable. No rows or hashes are exported. Rollback and a new connection verify the catalog, dataset, row counts and absence of temporary roles and indexes. Failed verification stops later scales.

## Bounds, recovery and interpretation

| Control | Limit |
|---|---|
| Primary scales | Two to four distinct ascending presets from 1k, 10k, 100k, 1M |
| Aggregate records | 1,000,000 per dataset and 1,111,000 over the run |
| Work | 1–2 warm-ups and 3, 5 or 7 measurements per side. Up to 64 executions including the two paired equality checks per scale |
| Time | Default 5 s statements, 1 s locks, 600 s generation per scale, 30 s trial, 900 s overall. Cancellation and verified cleanup may take additional time |
| Space | Day 9 estimate including WAL, plus 64 MiB temporary allowance and, for index trials, four estimated heaps plus 16 MiB. Peak must fit budget and leave the reserve. The actual relation-size check still applies before DDL. Cumulative estimates sum sequential allowances. No hard filesystem quota |
| Input and output | Fixed-length JSON up to 32 KiB, 8,000 SQL bytes, one latest result under 512 KiB |

Cancellation signals the generator at batch checkpoints or calls PostgreSQL cancellation through the experiment engine. A committed clear cannot be undone by cancelling later. Previously verified measurements remain labeled. If interrupted, inspect Performance Lab. Clear a failed, cancelled or interrupted marker only after identity and emptiness checks. If rollback or ownership is uncertain, stop and inspect the sandbox service before reuse. No automatic resume or unverified deletion. A process restart loses in-memory plans and results. The durable dataset marker survives.

All bounded samples count. Report median, min, max and median absolute deviation (MAD), with no tail percentile. Plan nodes and shared blocks correspond to the median execution. Planning is a separate median. Compare baseline first and then indexed under the same conditions. Cache warming, parallel workers, statistics and index construction can affect comparisons. Day 10 classification is unchanged. A range exceeding both the absolute gap and 25% of baseline is inconclusive. Otherwise a directional label needs at least 10% and 0.1 ms absolute change. Nonpositive timings yield no ratio. Short series give limited confidence. Baseline changes compare adjacent measured sizes only. No complexity inference, deployment instruction or extrapolation.

## Local API

Use /docs for request schemas. GET /api/simulations/capabilities returns bounds. POST /api/simulations/preview accepts this shape with a real sandbox UUID. Omit candidate for baseline only.

```json
{
  "sandbox_id": "00000000-0000-0000-0000-000000000000",
  "primary": "sandbox_subjects",
  "sql": "SELECT id, label FROM sandbox_subjects WHERE region_id = 42",
  "scales": [{"sandbox_subjects": 1000}, {"sandbox_subjects": 10000}],
  "candidate": {"table": "sandbox_subjects", "columns": ["region_id"]},
  "seed": 42, "distribution": "uniform", "warmups": 1, "repetitions": 3
}
```

Under /api/simulations/{preview UUID}, POST /start with an empty JSON object for an empty workspace or the confirmed replace UUID in the replace field. GET the run URL for progress and results. POST /cancel interrupts it. GET /export downloads a versioned qf-scale-1 snapshot. The plan includes the SQL template, binding types, schema and query fingerprints, scales, environment and limits. Re-enter literal values privately when reproducing. The query fingerprint identifies structure only. Completed entries include dataset identity, generation seconds, measured database bytes, profiles, outcome and cleanup. State, current scale, elapsed seconds and error distinguish partial runs. Day 12 CLI and HTTP work and Day 13 saved comparisons remain separate.

## Real checkpoint

Run once on a disposable project with the documented environment and adequate free space. The default budget cannot cover this workload. This run used the existing configurable 4 GiB ceiling, unchanged 2 GiB reserve, one CPU and 768 MiB memory.

```sh
DATASET_MIB=4096 docker compose -p qf11lab --profile test run --build --rm -e QF_SCALE_LARGE=1 test uv run --frozen pytest tests/test_sandbox.py -k simulation -qs --tb=short
```

[Machine-readable measurements](../evidence/day-11-scales.json) include the schema, fixture SQL, raw samples, server settings and plans. PostgreSQL 17.12 generated public.qf_sales with identity bigint primary key and non-null integer customer_id and amount. Uniform seed 42, customer_id = 42, one warm-up and three measured runs per side. A separate baseline-only trial measured 0.022 and 0.247 ms for 1k and 10k rows. The four-scale paired run took 3.449 s overall.

| Rows | Output | Median ms, base → indexed | MAD ms, base → indexed | Hits, base → indexed | Build ms | Index bytes | Outcome |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1,000 | 1 | 0.023 → 0.002 | 0 → 0 | 6 → 3 | 0.341 | 40,960 | No meaningful improvement |
| 10,000 | 11 | 0.210 → 0.006 | 0 → 0 | 55 → 13 | 1.649 | 114,688 | Improved |
| 100,000 | 100 | 2.119 → 0.029 | 0.008 → 0.003 | 541 → 101 | 18.619 | 704,512 | Improved |
| 1,000,000 | 999 | 9.671 → 0.250 | 0.140 → 0.012 | 5,406 → 988 | 314.632 | 7,340,032 | Improved |

Shared reads were zero throughout. Sequential scans became an index scan at 1k and bitmap heap/index scans thereafter. The largest baseline used Gather over a sequential scan. Every result check and rollback passed. The 38.68× largest observed ratio is specific to this run. The [earlier noisy observation](../evidence/day-10-index.json) remains inconclusive.
