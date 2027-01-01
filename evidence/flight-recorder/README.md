# QueryFlight films

**Your backend works today. Will it survive tomorrow’s scale?**

[Evidence PDF](QueryFlight.pdf) · [Engineering record](../README.md) · [Recorded Codex excerpts](../TRANSCRIPTS.txt) · [Try the workflow](../../docs/DEMO.md)

![Selected frames from the QueryFlight trailer](preview.gif)

## Trailer

[Timed transcript · 0:59](trailer.txt). [Watch the trailer](https://panda-510.github.io/QueryFlight/#trailer) or [download the MP4](https://github.com/panda-510/QueryFlight/releases/download/v1.0.0/trailer.mp4). A successful five-order response can hide six queries. Follow the trace, compare eager loading and set a two-query budget. The final [million-scale measurements](../final-hardening/PERFORMANCE.md) are separate controls at `07b5568`. Ten workers completed one million requests over time.

## Technical demo

[Timed transcript · 4:09](demo.txt). [Download the technical demonstration](https://github.com/panda-510/QueryFlight/releases/download/v1.0.0/demo.mp4). Both films are silent, captioned and edited for reading time. Original capture at `e85d281` used Playwright in an isolated five-service Compose project.

| Seek | What the recording establishes |
| --- | --- |
| 0:05 | The seeded shop responds successfully. Lazy and eager loading return equivalent results with six and two SQL calls. Inspect the possible N+1 pattern. |
| 0:49 | Connect an authorized PostgreSQL fixture read-only. Recreate supported structure separately and generate 1,000 skewed rows. |
| 1:29 | The initial index trial saves only 0.022 ms. Scale Lab uses a separate uniform dataset. At 10,000 rows, the median falls from 0.226 to 0.007 ms. Result checks match and rollback is verified. |
| 2:16 | Import GET /ok from an independent OpenAPI fixture. All 100 requests succeed with 23.59 successful responses/s and 5.132 ms p95. This run used five configured workers and a cap of 25 starts/s. The separate PR 22 control ran unpaced with ten workers against a two-byte loopback receiver and recorded 2,875.996 successes/s. This small local sample does not establish production capacity. |
| 3:00 | Fresh shop traces exercise a required two-query budget. Six fails and two passes. The separate [CI workflow](../../.github/workflows/performance.yml) documents automation. |
| 3:34 | Delete the disposable sandbox and disconnect. [Normalized source dump digests](source.txt) match at the two checkpoints. |
| 3:53 | Install from a source archive with the [private configuration step](../../README.md#setup). |

Two recording selectors required another take after the scale and budget actions. No application changes were needed. Timing comes from the UI. The films include cuts and pauses. Synthetic SQL and external HTTP measurements describe different workloads.

The [earlier audit](../acceptance/MATRIX.md), [R01 live recheck](../../docs/RELEASE_QA.md#r01-live-browser-acceptance) and [hardening suite](../final-hardening/README.md) retain their own verification boundaries.
