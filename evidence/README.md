# QueryFlight — Engineering Flight Recorder

**Test your backend at tomorrow's scale, today.** Follow a performance question from a five-order demo to a failing CI budget. QueryFlight runs locally without a runtime AI service. Codex assisted development and verification.

[**14-page evidence PDF**](flight-recorder/QueryFlight.pdf) · [Trailer · 0:59](flight-recorder/README.md#trailer) · [Technical demo · 4:09](flight-recorder/README.md#technical-demo) · [Codex transcript excerpts](TRANSCRIPTS.txt)

Start with the [recorded workflow](flight-recorder/README.md) for a five-order trace, a verified index trial and a failing then passing budget. The [interactive edition](https://panda-510.github.io/QueryFlight/) includes both films. The [public release](https://github.com/panda-510/QueryFlight/releases/tag/v1.0.0) includes the runnable source and offline evidence.

[Original five-page PDF](QueryFlight-evidence.pdf) · [Demo script](../docs/DEMO.md) · [Recorded exchanges](INTERACTIONS.md) · [Full log](LOG.md) · [Commit history](https://github.com/panda-510/QueryFlight/commits/develop/) · [Release status](../docs/SUBMISSION.md)

## Start with the evidence

| Which build? | What was actually verified? |
|---|---|
| [PR 21](https://github.com/panda-510/QueryFlight/pull/21) · `8940c85` | [90-capability matrix](acceptance/MATRIX.md). 62 fresh and 28 reused checks. 87 passed, three partial, zero failed or untested. Destructive removal, overhead freshness and shutdown attribution remained partial. |
| [PR 22](https://github.com/panda-510/QueryFlight/pull/22) · `07b5568` | [23 findings](final-hardening/README.md), 17 actionable corrections. 485 backend passes, 81 packaged browser passes, one duplicate mobile lifecycle skipped and a separate commerce pass. These supersede the earlier suite totals. The entire original matrix was not repeated. |
| [Merge 123c242](https://github.com/panda-510/QueryFlight/commit/123c2428e3c8d95769b7896561b4d6ac91661ace) | Identical tree to `07b5568`. [Push](https://github.com/panda-510/QueryFlight/actions/runs/52573097671), [PR](https://github.com/panda-510/QueryFlight/actions/runs/52573108200) and [performance](https://github.com/panda-510/QueryFlight/actions/runs/52573108130) checks passed 7/7 on the approved head. [Develop](https://github.com/panda-510/QueryFlight/actions/runs/52776736440) passed 3/3. Owner approved the disclosed limits. |
| [PR 23](https://github.com/panda-510/QueryFlight/pull/23) · `e85d281` | Day 19 documentation merged. Seven checks passed on `9fdfa0f` and [three on develop](https://github.com/panda-510/QueryFlight/actions/runs/52785207495). The presentation uses this packaged tree. This recording predates publication. |

## Eight stages of engineering

The owner set scope, challenged results and authorized merges. The task descriptions below summarize intent. [Prompt and response excerpts](INTERACTIONS.md) preserve actual wording. [Recorded model and effort intervals](CODEX_SETTINGS.md) distinguish configured settings from unavailable routing information.

| Stage | Human decision and objective | Codex work and verifiable outcome |
|---|---|---|
| Understand | Keep the lab local and start with one working system. | Inspected Git and repository instructions, documented constraints and boundaries. [Foundation record](LOG.md) · [PR 1](https://github.com/panda-510/QueryFlight/pull/1), `6bf06e1` |
| Plan | Adopt a 20-day deadline and Day 15 freeze. | Reconciled [product scope](../docs/PRODUCT.md) and [milestones](../docs/PLAN.md) with [AGENTS.md](../AGENTS.md). [PR 4](https://github.com/panda-510/QueryFlight/pull/4), `9ef22e0` |
| Build | Require evidence for repeated SQL and isolate experiments. | Implemented cursor attribution, PostgreSQL sandbox trials and HTTP controls across scoped PRs. [PR 6](https://github.com/panda-510/QueryFlight/pull/6), `86860c2` · [Architecture](../docs/ARCHITECTURE.md) |
| Test | Verify a genuinely independent host and preserve failed trials. | Used Docker, pytest, Chromium and independent counters. [PR 18](https://github.com/panda-510/QueryFlight/pull/18), `32470d7` · [Transport investigation](day-17/HTTP.md) · [New host checks](final-hardening/HOST.md) |
| Review | Owner reopened R01 after manual testing and required another safety pass. | Compared running and checked-out code, inspected real behavior and corrected release issues. [PR 20](https://github.com/panda-510/QueryFlight/pull/20), `c53e941` · [PR 21 corrections](../docs/RELEASE_QA.md#focused-corrections-after-pr-20) · [PR 22 findings](final-hardening/README.md) |
| Document | Make results reproducible for developers and judges. | Combined [PR 21 verification](LOG.md#pr-21-merge-verification) and [acceptance](acceptance/README.md) in `d98b07c`, then reconciled the hardening merge in `ddd8ef8`. [Guide](../docs/EXTERNAL_INTEGRATION.md) · [Screens](#application-screenshots) |
| Ship | Owner authorized publication and retained manual submission. | [v1.0.0](https://github.com/panda-510/QueryFlight/releases/tag/v1.0.0) at `2fb045d` passed [signed-out download and installation checks](../docs/SUBMISSION.md). |
| Automate | Make a controlled regression fail the gate. | [PR 14](https://github.com/panda-510/QueryFlight/pull/14), `3a5beb3` established [GitHub Actions](../.github/workflows/performance.yml). [Recent controls](final-hardening/PERFORMANCE.md) returned exits 0, 5, 0 for both HTTP and SQL. No scheduled-task claim. |

## The owner caught what a fixture missed

The packaged commerce fixture passed, yet the owner saw **0/3 supported tables**. The serving extractor matched older code. Codex verified the live process, replaced only the app, retained database volumes and asked the owner to reconnect. The authorized live browser run then supported **3/3**, verified rollback and deletion, and recorded five matching source checkpoints. The exact old image revision was unavailable. [R01 account](../docs/RELEASE_QA.md#qf-r01-deployment-follow-up) · [Recorded steps](LOG.md#r01-live-acceptance-on-pr-20) · [Five engineering case studies](day-18/CASE_STUDIES.md)

## Independent review and scale

Six [acceptance assignments](acceptance/README.md) covered [installation](acceptance/a.md), [database](acceptance/b.md), [tracing](acceptance/c.md), [HTTP](acceptance/d.md), [budgets](acceptance/e.md) and [browser UX](acceptance/f.md). Separate Codex assignments covered inbound policy, SQL, instrumentation, imports, container cleanup and [independent verification](final-hardening/HOST.md). The [GitHub review request](https://github.com/panda-510/QueryFlight/pull/22#issuecomment-8193673565) remained unconfirmed at merge. Automated checks do not establish human usability acceptance.

The constrained control committed one million synthetic integer keys in **3.620475 s**. A separate two-byte loopback test completed one million HTTP requests with ten workers at **2,875.996/s**, zero failures and zero timeouts. [Method and limitations](final-hardening/PERFORMANCE.md) · [Raw results](final-hardening/http-1000000.json) · [Resource record](final-hardening/resources-1000000.json) · [Earlier slower and faster trials](../docs/MEASUREMENTS.md)

## Application screenshots

These are application captures from the original audits. They do not depict Codex conversations.

[Overview](acceptance/f-home-1440.png) · [Mobile](acceptance/f-home-390.png) · [N+1 comparison](acceptance/f-comparison-1440.png) · [Index trial](acceptance/b-index.png) · [Scale Lab](acceptance/b-scale.png) · [Budget failure](acceptance/e-budget.png) · [R01 experiment](release-qa/r01/experiment.png)

## Historical records

The following Day 1 notes reflect the publication state at that time.
## Day 1 collected evidence

- `LOG.md`: actual Understand, Plan, Build, Test and self-review work, limitations and implementation commit.
- `day-01-checks.txt`: sanitized excerpts from actual Docker/backend/browser command outputs.
- `day-01-clean-start.txt`: clean committed-source startup and smoke-check result.
- `screenshots/day-01-{desktop,mobile}-{overview,response,loading,error,empty}.png`: actual Playwright screenshots at 1440px and 390px widths. Overview/response use the real local API; loading/error/empty are deliberately induced browser-test states.

## Publication evidence — 2026-12-09

- [PR #1](https://github.com/panda-510/QueryFlight/pull/1), published to the existing private repository after explicit owner approval.
- `day-01-github-ci.json`: sanitized actual PR job results and log excerpts for head `4e62347`.
- [Successful PR CI](https://github.com/panda-510/QueryFlight/actions/runs/48361283696), including the `browser-evidence` artifact, and [successful push CI](https://github.com/panda-510/QueryFlight/actions/runs/48361243590).
- [Codex review request](https://github.com/panda-510/QueryFlight/pull/1#issuecomment-7559858934): no review outcome is claimed before an actual response.

At this Day 1 checkpoint the repository was private and no release had been published. See [the final handoff](../docs/SUBMISSION.md).
