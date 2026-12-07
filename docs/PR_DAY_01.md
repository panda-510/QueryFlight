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

No Day 2 functionality: tracing, analysis, scale jobs, benchmarks, experiments and baselines remain explicitly planned. Initial schemas use `create_all`; migrations, authentication and hosted quotas are deferred. One Starlette test-client deprecation warning remains. Chromium is the only browser tested. GitHub Actions is configured; its remote results will be verified after an approved push. No independent human review, release or deployment is claimed.
