# Decisions
Proposed: narrow stack, local-first, no runtime AI, fixed hosted scenarios. Confirm against existing repository. Record date, decision, alternatives and rationale.

## 2026-12-08 — Day 1 foundation

- Confirmed the repository had no application implementation; retained the starter documents and milestone scope. Local `main` and remote `main` both pointed to `d8204fe`; created `develop` there, then `feature/01-foundation` from `develop`. No push or merge is authorized yet.
- Use React 19 + TypeScript + Vite, FastAPI + SQLAlchemy 2 + psycopg, and PostgreSQL 17. Keep dependencies in npm/uv lockfiles. Avoid a separate API gateway or microservice layer for this slice.
- Interpret the PostgreSQL-only target rule alongside the requested SQLite setup: PostgreSQL owns the demo workload; SQLite owns only local metadata. SQLite is never used as a substitute for PostgreSQL integration verification.
- Serve the production UI from FastAPI on one origin. Native Vite development proxies API calls. This avoids CORS configuration and a second production HTTP server.
- Use Tailwind v4's Vite plugin and the official shadcn Button source, adapted to the existing local class utility and individual Radix Slot package. Reuse semantic tokens and Lucide icons; no chart library until there is real measured data.
- Use a fixed `shop-v1` fixture with integer cent prices, stable IDs and UTC dates. Seed in one PostgreSQL transaction with an advisory lock; preserve recognized fixtures and reject unrecognized nonempty data. A scaling generator belongs to Day 4.
- Readiness probes actual connections and initialized marker rows in both stores. Failures use HTTP 503 with sanitized messages. Liveness is independent of dependencies.
- Keep later navigation pages visible and explicitly unimplemented. No fake metrics, mock traces or inactive controls implying functional benchmark tools.
- Run backend integration tests on `queryflight_test` in a separate test service with temporary storage. Browser happy-path tests use real endpoints; injected failures and empty responses are labeled test fixtures, not application evidence of performance.
- Retain Docker volumes on ordinary shutdown. No automatic reset endpoint or destructive seed operation is exposed. Schema migrations and authenticated hosting are deferred.
