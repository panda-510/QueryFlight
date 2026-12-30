# Reading the measurements

Day 19 reused recorded trials. The earlier application audit and the later hardened controls ran on different revisions. The [audit](../evidence/acceptance/README.md) ran against 8940c85 on [macOS ARM64 with Docker](../evidence/acceptance/a.md). The [Compose configuration](../compose.yaml) caps sandbox PostgreSQL at one CPU and 768 MiB and the HTTP fixture at 0.5 CPU and 128 MiB. Host activity and caches can affect timing. Blank resource data should be treated as unknown.

## Latest controls · PR 22

The [hardened environment](../evidence/final-hardening/PERFORMANCE.md) supersedes earlier release headline numbers. A 2 CPU, 1 GiB Docker worker on macOS ARM64 exercised a separate synthetic receiver. The [raw HTTP report](../evidence/final-hardening/http-1000000.json) records 1,000,000 successful two-byte loopback GETs, ten workers and zero failures or timeouts in 347.706 s. Goodput was 2,875.996/s and approximate p50/p90/p95/p99 were 2.764/5.638/7.294/12.449 ms. No warm-ups, pacing or retries. The [receipt record](../evidence/final-hardening/resources-1000000.json) shows ten connections and none left active.

PostgreSQL 17.12 with 1 CPU and 768 MiB committed 1,000,000 distinct synthetic integer keys in 500 batches in 3.620475 s through join and commit. Database size was 68,515,507 bytes. Wider trials refused the default 2 GiB budget and passed under the documented 4 GiB test budget. Both controls were slower than earlier measurements under different conditions. Neither establishes a causal effect of hardening.

A separate commerce fixture verified matching source digests, rollback and paired medians at 1,000, 10,000 and 100,000 synthetic rows. At 100,000 rows the fixed-order execution medians were 3.032 and 0.010 ms. This does not measure an HTTP improvement. Current HTTP and SQL gates returned 0, 5 and 0 for healthy, deliberately regressed and corrected results.

## Earlier acceptance measurements · 8940c85

| Question | Controlled comparison | Observation and limit |
|---|---|---|
| Can eager loading reduce calls? | [Five demo orders](../evidence/acceptance/e.md), equivalent responses, one request per trace, count cursor events | Lazy 6 → eager 2. An [independent host](../evidence/acceptance/c.md) also produced QFR001 for one list plus four child queries under a three-second statement limit. Counts alone cannot quantify latency savings. |
| Does the proposed key help? | [Synthetic fixture](../evidence/acceptance/b.md), 1,000 skewed rows, seed 73, region predicate, original scan vs indexed | 0.035 → 0.004 ms median. The 0.031 ms gap is below 0.1 ms. No meaningful improvement. |
| Does size change the result? | [Paired Scale Lab](../evidence/acceptance/b-scale.png) at 1,000 and 10,000 rows, same predicate | At 10,000 rows 0.252 → 0.005 ms with matching results and rollback. No extrapolation. |
| Are the source and sandbox distinct? | [Database audit](../evidence/acceptance/b.md), compare normalized schema dumps with records and sequence values across generation, experiment, scaling and deletion | Pre/post SHA-256 matched. PostgreSQL confirmed deletion. Snapshots cannot prove continuous invariance. |
| What reaches the endpoint? | [Packaged GET](../evidence/acceptance/d.md), ten workers, no warm-up. Unconfirmed 1,000 calls refused, zero received | 999/999 HTTP 200 in 4.567381 s at 999 requested. Independent receipt counts matched. This is a confirmation boundary exercise. |
| Will a rule catch a change? | [Trace gate](../evidence/acceptance/e.md), reference 2, current 6 queries, same workload | Maximum 2 failed (exit 5). Maximum 6 passed with the same measurements. This tests policy semantics. It does not demonstrate a faster revision. |

[Trial method](INDEX_EXPERIMENTS.md) uses one warm-up then three timed executions per side in fixed order. Compare median PostgreSQL execution times, separately from build cost, planning time and estimated planner units. Warm caches may favor the second arm. Measured execution is confined to the sandbox.

## Historical controls

- [Generation](SYNTHETIC_DATA.md) started empty on PostgreSQL 17.12, one CPU, 768 MiB. Uniform seed 42, integer primary key only, 500 batches of 2,000. One million distinct committed keys in 1.776791 s including worker join and commit, excluding preview and independent count. Database size 83,793,587 bytes. Storage budget and free-space reserve each 2 GiB. Wide related schemas can cost much more. The million-row cap is aggregate.
- [Independent app](../evidence/day-15/README.md) on PostgreSQL 17.12 used 50,000 synthetic items for a latest-items SELECT. A temporary created_at index cost 9.74 ms to build. Median execution moved from 4.708 to 0.007 ms. HTTP calls were separate. [R01](RELEASE_QA.md#r01-live-browser-acceptance) later recorded 0.230 → 0.006 ms, a 1.835 ms build and five matching source checkpoints on a different installation.
- [Original trials](../evidence/day-17/README.md) used a two-byte loopback GET on Apple Silicon, 16 GB, Python 3.12.16. One million attempts at ten workers had 95 timeouts. Four workers with a longer timeout still had two. One worker completed all calls. [Worker-local transports](../evidence/day-17/HTTP.md) repeated ten workers, five-second timeout, 3,600-second deadline, no retries, warm-up or pacing. Independent receipts confirmed one million successes in 269.048 s, 3,716.808/s, approximate p95 3.794 ms. This engine-only control excludes Docker, browser, network distance and TLS. One million is total calls, never simultaneous users. [Resource samples](../evidence/day-17/worker-local/resources-1000000.json) apply to this trial only.
