# Day 17 HTTP verification

See the [HTTP completion review](HTTP.md) for independent PostgreSQL CRUD, timeout diagnostics and the successful ten-worker million-request rerun. The following original trials predate the transport correction.

[Reproduce the trials](../../docs/TESTING.md) with the [loopback verifier](../../backend/scripts/verify_http_scale.py). Each fresh client used the QueryFlight engine and a separate asyncio HTTP/1.1 receiver on an ephemeral loopback port. The harness supplied the lifecycle semaphore directly. No browser or Docker overhead is included in these engine trials. Apple Silicon, 16 GB RAM, macOS 27.0.1, Python 3.12.16 and HTTPX 0.29.0. No warm-ups, pacing, retry or TLS. GET /ok returns two bytes. Deadline 3,600 seconds. Other development activity shared this machine.

## Outcomes

All scheduled attempts started and completed. Each receiver count matched the client's HTTP 200 count. Rates are completions per measured second. Latencies in milliseconds include timeouts. Percentiles above 10,000 scheduled measurements are approximate upper edges of 1.02-ratio bins, capped at the observed maximum. The smaller trials use exact nearest ranks.

| Attempts and report | Workers | Received | Timeouts | Seconds | Total/s | Good/s | Failed/s | p50 | p90 | p95 | p99 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [1,000](http-1000.json) | 10 | 1,000 | 0 | 0.592 | 1690.146 | 1690.146 | 0.000 | 3.693 | 9.912 | 11.015 | 15.044 |
| [10,000](http-10000.json) | 10 | 10,000 | 0 | 7.208 | 1387.392 | 1387.392 | 0.000 | 3.513 | 13.711 | 20.880 | 37.059 |
| [100,000](http-100000.json) | 10 | 100,000 | 0 | 57.067 | 1752.326 | 1752.326 | 0.000 | 2.710 | 15.176 | 17.432 | 29.171 |
| [1,000,000](http-1000000.json) | 10 | 999,905 | 95 | 481.349 | 2077.494 | 2077.297 | 0.197 | 3.238 | 6.738 | 9.069 | 16.426 |
| [1,000,000](four-workers/http-1000000.json) | 4 | 999,998 | 2 | 314.772 | 3176.903 | 3176.897 | 0.006 | 1.112 | 1.203 | 1.252 | 2.553 |
| [1,000,000](one-worker/http-1000000.json) | 1 | 1,000,000 | 0 | 378.355 | 2643.020 | 2643.020 | 0.000 | 0.352 | 0.382 | 0.413 | 0.930 |

Ten workers used a five-second timeout. The first million-attempt run failed the verifier's strict receipt check. The 95 timeouts remain unexplained. The separate four-worker trial used a 30-second timeout and also failed the strict check with two timeouts. The single-worker control used the same 30-second timeout and received all 1,000,000 requests. The first follow-up changed two parameters. These measurements cannot identify the cause or predict another application's throughput.

## Resources and cleanup

Client process CPU uses 100% per logical core. Peak RSS includes the Python runtime and imports. Snapshot bytes measure the largest sampled JSON serialization at roughly one-second intervals. Poll time includes serialization. See each linked resource file for initial RSS, timer delay and progress samples.

| Attempts and resources | Workers | CPU % | Peak MiB | Receiver CPU s | Receiver MiB | Peak / opened connections | Snapshot bytes | Max poll ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [1,000](resources-1000.json) | 10 | 77.18 | 77.31 | 0.03 | 74.64 | 10 / 10 | 2,723 | 0.24 |
| [10,000](resources-10000.json) | 10 | 74.29 | 78.30 | 0.22 | 74.44 | 10 / 10 | 4,963 | 4.85 |
| [100,000](resources-100000.json) | 10 | 78.95 | 79.11 | 2.05 | 74.75 | 10 / 10 | 20,955 | 1.15 |
| [1,000,000](resources-1000000.json) | 10 | 80.58 | 79.36 | 21.86 | 74.66 | 10 / 19 | 40,912 | 18.63 |
| [1,000,000](four-workers/resources-1000000.json) | 4 | 85.77 | 79.08 | 16.90 | 74.47 | 4 / 9 | 41,072 | 3.38 |
| [1,000,000](one-worker/resources-1000000.json) | 1 | 73.68 | 78.70 | 20.62 | 74.50 | 1 / 1 | 41,364 | 34.49 |

All six runs released the lifecycle permit and finished with zero workers and zero live receiver connections. Each phase retains at most 120 recent one-second intervals. Lifetime totals and three bounded latency distributions remain available. Exact sample storage is limited to small workloads. Resource observations are specific to these runs.

## Packaged browser and failure controls

- [Workload preset](preset.png) and [active dashboard](active.png). In a separate [Chromium trial](browser.json), returning from Connections took 96 ms until the cancel control was enabled. Navigation and reload issued only one start in total. [Cancellation](cancelled.json) showed 546 completions and zero in flight. The UI displayed cancellation after 1,303 ms including polling.
- [Desktop](rate-limit-desktop.png) and [mobile](rate-limit-mobile.png) show a paced 20-request rejection trial. A [separate control](control-429.json) recorded 20 HTTP 429 responses, 20 Retry-After headers and zero goodput. No automatic retries.
- [200 delayed requests](control-200.json) reached 50 in flight. [503 control](control-503.json) and [timeout control](control-timeout.json) each recorded ten failures. Browser trials used authorized local fixtures. They did not drive the million-request engine measurements.
