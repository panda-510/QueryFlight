# Known issues
Assessed on 2026-12-08 for the Day 1 foundation; publication status updated 2026-12-09.

| Severity / status | Issue | Reproduction / actual behavior | Expected follow-up |
|---|---|---|---|
| Scope / planned | Performance features are not implemented | Open Traces, Scale Lab, Experiments or Baselines: explicit planned-state page | Implement only on their assigned days; no Day 2 functionality included |
| Review / pending | Codex review availability is unconfirmed | [Review request posted on PR #1](https://github.com/panda-510/QueryFlight/pull/1#issuecomment-7559858934); no acknowledgment or submitted review at this snapshot | Await actual review; repository owner may need to enable the integration; do not infer approval |
| Workflow / limitation | Private-repository branch protection unavailable under current plan | GitHub returned HTTP 403 with an upgrade/public-repository requirement | Keep visibility unchanged; manually require successful configured checks and separate owner approval before merging |
| Low / open | GitHub Actions runtime warnings | Initial successful remote runs warn that checkout v4, setup-node v4, setup-uv v6 and upload-artifact v4 target Node 20 and run under forced Node 24 | Track a future Action version update; all configured jobs currently pass |
| Release / pending | No public release or hosted demo | [PR #1](https://github.com/panda-510/QueryFlight/pull/1) and successful CI exist in the private repository; no release/deployment published | Release/visibility decisions require separate authorization |
| Low / open | Test-client dependency deprecation | Backend tests emit a Starlette warning about `httpx`; all 20 tests pass | Migrate the test-client dependency when reviewed; no runtime behavior is affected |
| Scope / accepted | Initial schema uses `create_all` | Restart preserves existing tables; it does not migrate schema changes | Add migrations when a later milestone changes persisted schemas |
| Scope / accepted | Single local process, no authentication or hosted quotas | Compose binds to loopback; no public deployment is configured | Add hosting controls before exposing the application publicly |
| Verification / limited | Browser coverage is Chromium only | Desktop 1440×1100 and mobile viewport 390×844 tested | Firefox, WebKit, real mobile devices and full screen-reader audits remain untested |

Resolved during this session: missing project skills were supplied by the user; initial Python formatting issues were fixed; Docker build context now excludes nested virtual environments and databases; redundant shadcn utility packages were removed; ESLint was updated to a supported release; API docs use local assets and work through the Vite proxy. Chromium download timed out once and succeeded on its automatic retry. These are not outstanding application failures.
