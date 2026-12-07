# Known issues
Assessed on 2026-12-08 for the Day 1 foundation.

| Severity / status | Issue | Reproduction / actual behavior | Expected follow-up |
|---|---|---|---|
| Scope / planned | Performance features are not implemented | Open Traces, Scale Lab, Experiments or Baselines: explicit planned-state page | Implement only on their assigned days; no Day 2 functionality included |
| Release / pending | Remote CI, PR and release are not verified | Work remains on local `feature/01-foundation`; no remote run or public release URL exists | Push and open PR only after user approval; observe actual GitHub Actions results |
| Low / open | Test-client dependency deprecation | Backend tests emit a Starlette warning about `httpx`; all 20 tests pass | Migrate the test-client dependency when reviewed; no runtime behavior is affected |
| Scope / accepted | Initial schema uses `create_all` | Restart preserves existing tables; it does not migrate schema changes | Add migrations when a later milestone changes persisted schemas |
| Scope / accepted | Single local process, no authentication or hosted quotas | Compose binds to loopback; no public deployment is configured | Add hosting controls before exposing the application publicly |
| Verification / limited | Browser coverage is Chromium only | Desktop 1440×1100 and mobile viewport 390×844 tested | Firefox, WebKit, real mobile devices and full screen-reader audits remain untested |

Resolved during this session: missing project skills were supplied by the user; initial Python formatting issues were fixed; Docker build context now excludes nested virtual environments and databases; redundant shadcn utility packages were removed; ESLint was updated to a supported release; API docs use local assets and work through the Vite proxy. Chromium download timed out once and succeeded on its automatic retry. These are not outstanding application failures.
