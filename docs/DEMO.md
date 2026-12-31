# A four-minute, thirty-second demo

Use the hardened checkout for rehearsal. The linked audit screenshots show the earlier `8940c85` build. [Newer hardening controls](MEASUREMENTS.md) verify the same core workflows separately.

**Question** · Can we catch extra database work before it reaches users?

Prepare [the disposable stack](TESTING.md#prepare-the-demo-stack) before starting the clock. Use a fresh browser profile at http://127.0.0.1:8088 and the registered TLS fixture. Keep [the detailed rehearsal](../evidence/acceptance/OWNER.md) and the screenshots below open in spare tabs. Use public labels only. This original rehearsal script predates the separate [4:09 recording](../evidence/flight-recorder/README.md#technical-demo). It does not establish human usability acceptance.

| Time | Show and do | Say or check |
|---|---|---|
| 0:00–0:25 | [Overview](../evidence/acceptance/f-home-1440.png). Point to the seeded orders and the actual connection state. | “An endpoint can return the right five orders and still make six database calls. How do we detect that before a merge?” |
| 0:25–1:00 | Explore demo → Compare lazy and eager loading. Expand [the lazy trace](../evidence/acceptance/f-comparison-1440.png) and open query 2 in SQL Analyzer. | “These requests return equivalent results. Repeating a lookup suggests N+1. Here we can compare six calls to two directly.” Keep both traces. |
| 1:00–1:35 | Database → Test connection → Connect. Inspect app.sandbox_subjects. Performance Lab → external source → app → sandbox_subjects only → preview → create. | “A restricted reader inspects structure. This empty database is separate. We can test a second question safely. Does an index help a filter as the table grows?” |
| 1:35–2:15 | Preview and generate 1,000 skewed rows, seed 73. In Experiments paste the query below, review region_id, run and check rollback. | “Read the actual verdict. [The recorded trial](../evidence/acceptance/b-index.png) switched scans but saved only 0.031 ms. That was too small to call meaningful.” |
| 2:15–2:55 | Scale Lab → same table, SQL and key → 1,000 and 10,000 → preview and confirm replacement of this disposable data. Show [the chart](../evidence/acceptance/b-scale.png) and result checks. | “The recorded 10,000-row medians were 0.252 and 0.005 ms. These are synthetic samples. This is no production forecast.” |
| 2:55–3:55 | Baselines → eager trace. Enter orders, shop-v1, local, eager for workload, dataset, environment and revision. Create. Select lazy, change revision to lazy, Use current → SQL queries → maximum 2 → preview → evaluate. | “Back to the original endpoint. [Six exceeds two](../evidence/acceptance/e-budget.png). The offline CLI can turn this into exit 5 for a required check.” |
| 3:55–4:30 | Delete only the identified sandbox, verify deleted, disconnect. Show [source evidence](../evidence/acceptance/b.md), [repository](https://github.com/panda-510/QueryFlight/tree/develop) and [setup](../README.md#setup). | “Before and after source digests matched in the audit. Everything here runs locally. Use the reviewed checkout, generate private configuration and start Compose.” |

```sql
SELECT id, label FROM sandbox_subjects WHERE region_id = 42
```

If a step stalls, switch to its linked screenshot and label it as a previous run. If traces expire, run the two offline [gate commands](EXTERNAL_INTEGRATION.md#protect-the-result) separately. These are recorded HTTP p95 examples with exits 0 and 5. Never claim a live result from a screenshot. Stop on failed identity or cleanup checks and follow [recovery instructions](DATABASE_SANDBOX.md). Shut down the rehearsal project after the talk.
