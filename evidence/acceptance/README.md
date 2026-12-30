# QueryFlight · final product acceptance before Day 19

**Historical baseline only** · This audit predates PR 22. [Hardening verification](../final-hardening/README.md) tested the changed boundaries and repeated the large controls separately. The 90-row matrix has not been rerun on the merge commit.

**GO for Day 19 documentation and demonstration work.** Stop comprehensive testing here unless a new material defect or code change invalidates a result. This decision covers the frozen local product. Licensing, publication and submission are separate owner decisions.

[Feature matrix](MATRIX.md) · [Installation report](a.md) · [Owner walk-through](OWNER.md) · [Historical release QA](../../docs/RELEASE_QA.md) · [Codex log](../LOG.md)

| Evidence basis | PASS | PARTIAL | FAIL | NOT TESTED | Total |
|---|---:|---:|---:|---:|---:|
| Fresh product audit | 61 | 1 | 0 | 0 | 62 |
| Reused controls | 26 | 2 | 0 | 0 | 28 |
| Total | 87 | 3 | 0 | 0 | 90 |

The 90 units are acceptance checks grouped by user capability, operational behavior and safety boundary. They are not a count of separate products or test functions. Each row has one primary evidence basis. The three partial results concern destructive uninstall, historical-only overhead measurement and shutdown attribution. No critical workflow lacks adequate evidence.

## CI and revision

- Verified local and remote develop at `8940c857ee9506e06535433b22b26dbabb2d5bab`. [PR 20](https://github.com/panda-510/QueryFlight/pull/20) merged at c53e941 and [PR 21](https://github.com/panda-510/QueryFlight/pull/21) merged at 8940c85. Unpublished `docs/pr-21-verification` remains at b2da0c8. The audit is a separate local documentation branch.
- The merge tree matched approved head dad3fe6. Rechecked seven successful checks across [push](https://github.com/panda-510/QueryFlight/actions/runs/52151285932), [PR](https://github.com/panda-510/QueryFlight/actions/runs/52151348289) and [performance](https://github.com/panda-510/QueryFlight/actions/runs/52151348263). The [develop workflow](https://github.com/panda-510/QueryFlight/actions/runs/52152308060) passed all three jobs. No new CI run was initiated. External Codex review was requested previously and remains unconfirmed.
- The [existing verification](../../docs/RELEASE_QA.md#measured-verification) recorded 449 backend passes and 79 packaged browser passes with one duplicate mobile lifecycle skip. The shared database case also exercises a narrow viewport. Focused checks below overlap those suites and must not be added to them.

## Selection and evidence quality

**Human decision.** The owner authorized independent acceptance under the freeze, prioritized actual behavior and forbade changes to the owner database. The halt condition was any P0 security, integrity or complete product failure, or P1 broken core workflow. We exercised weak points in new disposable environments and preserved prior negative trials.

**Fresh evidence.** Git history, [roadmap](../../docs/PLAN.md), product scope, route definitions, CLI commands, adapters, test sources, known issues and the evidence log informed the matrix. The audit used terminal commands, GitHub CLI, Docker Compose, PostgreSQL, Python, Chromium via Playwright and six independent agent assignments. No model or reasoning setting is inferred. Findings here are retrospective engineering summaries.

| Reviewer | Observed behavior and evidence |
|---|---|
| [A · installation](a.md) | GitHub clone, private setup, healthy Docker startup, uv CLI, restart and internal-network offline smoke. Provisioning commands totaled 15.248 s with warm caches. |
| [B · database](b.md) | TLS and login negatives, profile switching, actual synthetic generation, index rollback, scaling, source digest and deletion. |
| [C · instrumentation](c.md) | Independent FastAPI host, PostgreSQL 16.14, concurrent attribution, masking and three runtime finding types. |
| [D · HTTP](d.md) | Live import previews, authenticated calls, error accounting, exact receipts, CLI output and confirmation boundary. |
| [E · regressions](e.md) | Four browser cases and offline checks. A two-to-six query change reproduced a failed budget with exit 5. |
| [F · usability](f.md) | Twelve routes at two widths, theme, keyboard focus, recovery, real comparison and trace-to-editor handoff. |

**Reusable evidence.** Keep the [owner R01 results](../../docs/RELEASE_QA.md#r01-live-browser-acceptance), [confirmed CLI checkpoint](../release-qa/fixes/checkpoint.json), [independent application](../day-15/README.md), [HTTP transport and CRUD](../day-17/HTTP.md) and [large generator controls](../../docs/SYNTHETIC_DATA.md). The only app-module diff from c53e941 was HTTP validation guidance. Comparing the Day 17 merge with this revision showed no changes to the benchmark worker engine or generator. The accepted large-control suite followed the sandbox corrections. Repeating million-scale loads would not address an outstanding discrepancy.

**Superseded or incomplete.** The stale pre-R01 image, pre-correction CLI failure, old screenshots and earlier transport failures are diagnostic history. They do not certify this version. The historical ten-worker timeout trials remain visible alongside the corrected worker-isolation run. No independent tester session, cold offline install, native Windows/Linux-host verification, physical mobile device, screen reader, production workload or remote enterprise deployment was claimed. The package runs Linux containers on a macOS host. Unpublished SDKs, cross-process ingestion and automated OAuth are outside the implemented inventory.

## Lead checks

The [packaged OpenAPI inventory](openapi-paths.txt) lists 56 paths. Mounted runtime demo routes are verified separately. The [packaged probe](static.txt) exercised live and ready, shop list/detail, an absent order, HTML and API recovery, bad origin, unsupported method and all seven SQL rules. The fresh CLI returned JSON readiness from outside the checkout. Browser refresh during a rate-limited 100-call GET preserved a single start. Cancellation completed and a subsequent sequential, capped 10-call fixture run returned ten 429s with Retry-After and zero successful throughput. The [screenshot](ratelimit.png) shows the distinction between completions and successful requests.

## Safety and source preservation

- Verified restricted privileges and failed credentials, CA and hostname controls in [B](b.md). Source schema, row and sequence dump digests matched pre/post. Empty creation, synthetic-only experiments and final deletion were observed. The earlier owner R01 comparison covered five checkpoints and remains intact. Endpoint equality cannot establish continuous immutability. No owner source access or writes were needed.
- A 1,000,001-row preview was refused. Identity collision, interrupted generation and resource controls rely on the previous verified regressions. The B browser’s injected recovery states are distinct from actual R01 cancellation. Sandbox sequence values may advance until verified clearing. HTTP cancellation cannot undo completed writes.
- A disallowed origin returned 403. Unregistered API ports were refused, redirects were not followed and sensitive markers were absent from sampled traces and exports. Successful static SQL responses can contain submitted SQL literals. Use synthetic inputs. Destination previews display the approved origin by design.
- The lead sampled 20,375 bytes of installation logs and 8,963 bytes of HTTP-service logs before the final rate-limit check. No configured secret or tested credential-pattern matches appeared. B independently checked database-stack app logs. Screenshots were visually inspected. These checks are bounded, not a guarantee of absence in all environments.
- Only dedicated audit projects were stopped. No volumes were deleted. All inventoried volumes remained and the existing owner app and database containers were still running. The inventory began after parallel setup started. Seven container IDs disappeared during cleanup, consistent with the three-service and four-service audit stacks. Historical Docker events were unavailable for individual ID attribution. The audit left 18 named test volumes on this host.

## Findings and severity

| Severity | Evidence, cause and impact | Minimum action |
|---|---|---|
| P0 / P1 | No new material security, integrity, installation or functional failure reproduced. | No fix cycle requested. |
| P2 documentation | [Demo notes](../../docs/DEMO.md) still describe later scenarios as unavailable. The real comparison, index and gate checks contradict this Day 4-era blanket statement. A presenter could skip working flows. | Reconcile the walkthrough with verified scenarios before demonstration. Keep the distinction between separate supported flows and an automatic pipeline. |
| P3 documentation | [SQL analysis](../../docs/SQL_ANALYSIS.md) still says no dark theme, and the opening [Explorer description](../../docs/REQUEST_EXPLORER.md) predates runtime findings. The browser showed both. [Product proposals](../../docs/PRODUCT.md) also contain obsolete import status. | Label historical passages and refer to current scope and captures during documentation work. |
| P3 diagnostic | Existing QF-R08 can attribute shutdown cancellation to an operator. Previous checks observed resource release and correct counts. | Do not rely on that label for forensic attribution. |
| P3 operational | Current overhead on other workloads is unknown. Existing build chunk and dependency deprecation advisories remain. | Avoid universal performance claims and track advisories separately. |

The basic README setup was sufficient for the demo. Extra fixture profiles require the documented test configuration. The CLI requires host uv. The dashboard is unauthenticated and loopback-only. Tracing requires the in-process adapter, PostgreSQL is the only target, schema support is conservative, and synthetic gains do not predict production speedups. Human usability and project license approval remain open before public release. No Day 19 work, publication, submission or remote branch change is part of this audit.

## Browser evidence

[Overview desktop](f-home-1440.png) · [Overview mobile](f-home-390.png) · [Comparison desktop](f-comparison-1440.png) · [Comparison mobile](f-comparison-390.png) · [Index trial](b-index.png) · [Scale Lab](b-scale.png) · [HTTP rate limiting](ratelimit.png) · [Budget failure](e-budget.png)
