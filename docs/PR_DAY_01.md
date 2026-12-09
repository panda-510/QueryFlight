# PR title

feat(foundation): establish local QueryFlight demo and dashboard

Base: `develop`
Head: `feature/01-foundation`

## Description

The repository previously contained only a README and an uncommitted planning kit. This change provides a runnable Day 1 foundation: Docker Compose starts PostgreSQL, seeds a deterministic synthetic shop, initializes SQLite workspace metadata, and serves a React dashboard from FastAPI on one origin. Running the demo request now returns real orders and displays database-backed fixture counts and health.

The frontend uses TypeScript, Tailwind tokens, shadcn Button and Lucide icons. The backend separates configuration, database lifecycle, shop models/routes, metadata and health checks. Read endpoints validate bounded inputs; dependency failures return sanitized errors. API docs use bundled assets. Local ports bind to loopback, configuration secrets stay server-side, and a separate temporary PostgreSQL service supports destructive integration tests.

## Validation

- Docker Compose startup from fresh volumes and final image readiness verified locally, including a clean source archive of implementation commit `3282160` with isolated volumes.
- 20 backend tests passed against PostgreSQL and SQLite; Ruff lint/format passed.
- Frontend lint, TypeScript and production build passed.
- 8 Playwright checks passed at 1440px and 390px widths, including real demo responses, keyboard access, no document overflow, error recovery and local-only API docs.
- Actual screenshots, lifecycle evidence and known limitations are recorded in `evidence/LOG.md` and `docs/KNOWN_ISSUES.md`.

## Scope and limitations

No Day 2 functionality: tracing, analysis, scale jobs, benchmarks, experiments and baselines remain explicitly planned. Initial schemas use `create_all`; migrations, authentication and hosted quotas are deferred. One Starlette test-client deprecation warning remains. Chromium is the only browser tested. No independent review approval, release or deployment is claimed.

## Published PR and CI snapshot — 2026-12-09

[PR #1](https://github.com/panda-510/QueryFlight/pull/1) is open into `develop`. Both [push CI](https://github.com/panda-510/QueryFlight/actions/runs/48361243590) and [PR CI](https://github.com/panda-510/QueryFlight/actions/runs/48361283696) passed for `4e62347`: backend, frontend and Compose/browser jobs succeeded. Remote logs report 20 backend tests passed (one warning) and 8 Playwright checks passed. The PR run includes a `browser-evidence` artifact.

[Codex review was requested](https://github.com/panda-510/QueryFlight/pull/1#issuecomment-7559858934); no acknowledgment or completed review was available at the evidence snapshot. Non-blocking Action runtime warnings and the private-repository branch-protection plan limitation are recorded in `KNOWN_ISSUES.md`. Publication is authorized; merge is not. Later documentation-only check results are reported on the PR to avoid representing an earlier head's result as a later head's verification.
