# QueryFlight · Codex configuration and capability record

Aditya Panda developed QueryFlight as an individual project with Codex. These settings come from the local **Build QueryFlight foundation** thread. The cutoff is the last presentation turn before the final publication request, through 2026-12-31 16:01:08 UTC (turn start). No raw chat export or private session identifier is included.

## Recorded configuration

| First turn in interval (UTC) | Parent turns | Recorded model identifier | Reasoning effort | Work in this interval |
| --- | --- | --- | --- | --- |
| 2026-12-07 19:17:07 | 1–3 | `gpt-6-astra` | high | Foundation, inspection and initial implementation |
| 2026-12-10 02:59:15 | 4–8 | `gpt-6-astra` | low | Day 1 verification and start of SQL analysis |
| 2026-12-12 06:35:30 | 9–25 | `gpt-6-astra` | high | SQL analysis, tracing, planning, runtime findings and start of estimated plans |
| 2026-12-14 18:06:20 | 26–35 | `gpt-6-luna` | high | Estimated plans, external PostgreSQL and sandbox work |
| 2026-12-19 14:02:48 | 36–37 | `gpt-6.3-astra` | low | Day 8 sandbox safety verification and merge |
| 2026-12-19 14:14:35 | 38–85 | `gpt-6.3-astra` | medium | Synthetic data through release hardening, documentation and presentation |

Method. Order the first `turn_context` for each distinct `turn_id` in the project thread. Read its UTC timestamp, `model` and `effort`. Repeated contexts agreed. Independent extraction matched all six intervals across 103 contexts and 85 distinct turns. Match milestone names to the associated requests and compare the sequence with [Git history](https://github.com/panda-510/QueryFlight/commits/develop/). A milestone can span several settings. These are recorded configuration values. They cannot establish per-call routing, a public product name or the reason for selecting a setting.

Direct child sessions were identified by matching the parent thread field in local session metadata. All 36 located before the cutoff recorded `gpt-6.3-astra` with medium effort. There were 38 parent `spawn_agent` calls across 11 turns and 10 follow-up calls. A call count cannot establish completed reviews. The missing correspondence and any unrecorded settings remain unknown.

## Why these capabilities were used

The purposes below summarize the tasks and recorded results. They are separate from the [verbatim excerpts](TRANSCRIPTS.txt).

| Work | Recorded purpose and evidence |
| --- | --- |
| Planning | The owner set a 20-day delivery window and Day 15 freeze. Repository inspection reconciled [scope](../docs/PRODUCT.md) and [milestones](../docs/PLAN.md). |
| Implementation | Local edits, Git and terminal checks linked SQLAlchemy observations to FastAPI requests without adding runtime AI. See [instrumentation](../docs/RUNTIME.md) and [PR 3](https://github.com/panda-510/QueryFlight/pull/3). |
| Debugging | The owner challenged a fixture-only result. Running-image inspection and a live browser recheck traced the 0/3 mismatch to an older deployment. [R01](../docs/RELEASE_QA.md#r01-live-browser-acceptance) records the three supported tables and five source checks. |
| Parallel review | Separate Codex assignments covered six [acceptance areas](acceptance/README.md). [Hardening](final-hardening/README.md) separated route, SQL, instrumentation, import, container and verification work. No external human certification is implied. |
| Testing | Playwright exercised the packaged UI. PostgreSQL and an independent HTTP receiver supplied observed counts. [Method and limits](final-hardening/PERFORMANCE.md) keep failed trials visible. |
| Automation | [CI budgets](../.github/workflows/performance.yml) checked healthy, regressed and corrected controls. [PR 23](https://github.com/panda-510/QueryFlight/pull/23) and its [merge run](https://github.com/panda-510/QueryFlight/actions/runs/52785207495) preserve distinct check results. |
| Presentation | Browser recording, FFmpeg, Pillow and ReportLab produced the [films and PDF](flight-recorder/README.md). Desktop conversation screenshots were unavailable. The historical transcript selections retain their attribution. |
