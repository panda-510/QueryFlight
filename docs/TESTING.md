# Verification strategy
Unit: SQL normalization, repeated fingerprint heuristic, percentile calculation, baseline compatibility and thresholds, validation and redaction.
Integration: real PostgreSQL seeded fixture, request-to-query correlation, concurrent request isolation, failed SQL cleanup, index experiment, deterministic seed, timeouts and cleanup.
E2E: Playwright run demo, inspect trace, start benchmark, view comparison and baseline. Check mobile overflow and keyboard focus.
Safety: reject arbitrary URLs/SQL, excessive dataset sizes, concurrent jobs, invalid IDs. No production credentials. Verify hosted quotas.
CI: run backend lint/tests and frontend lint/typecheck/build on PRs; integration with PostgreSQL service; E2E when environment supports it. Never claim checks passed without actual output. Keep timing assertions tolerant; use query counts and invariants for stable CI.

## Day 1 checks

Run commands in README.md. Unit tests exercise password-safe configuration, dependency-independent liveness and SPA/API route separation. Integration tests require explicit opt-in and the exact disposable database name `queryflight_test`; they cover real PostgreSQL fixture reproducibility/idempotence, foreign-key joins, order totals and pagination, invalid bounds, configured statement timeout, SQLite persistence, and dependency failure responses. These tests are destructive only to the configured test schema; never use a database containing valuable data under that name.

Playwright runs Chromium at 1440×1100 and 390×844. The real API journey checks readiness, a five-order response, navigation and direct reload, skip-link keyboard access, absence of page errors and document overflow. Additional tests deliberately intercept HTTP responses to exercise loading, empty, error, retry and degraded-service states. These intercepted responses must not be described as measured backend results.

Screenshots are saved under `evidence/screenshots/`; inspect them visually before claiming UI review. CI uploads screenshots and failure traces. Current CI is a configured workflow until a remote run URL is available. No Day 2+ tests or performance measurements are claimed by the foundation suite.

## Day 2 checks

The owner-approved static-analysis milestone supersedes the original Day 2 tracing plan. See [SQL_ANALYSIS.md](SQL_ANALYSIS.md) for parser limits and rules. `test_analysis.py` covers AST/clauses/CTEs/nested queries/PostgreSQL syntax, fingerprint invariants, every rule's positive/negative cases and false-positive regressions. `test_analysis_api.py` uses a database-free app, real spawned workers, bounded requests, sanitized failures, capacity, timeout cleanup and OpenAPI validation. The integration suite verifies submitted static DELETE text does not modify the synthetic orders.

`frontend/tests/analyzer.spec.ts` exercises real analysis, fingerprints, examples, evidence expansion, CTE/window details, parsing errors, editing, byte-limit controls and reload. Deliberately intercepted responses test loading, capacity errors and stale-response cancellation; they are not real performance measurements. Both viewport projects run with two workers, matching local analyzer capacity. No external runtime requests or page errors are allowed in the primary analyzer journey. Screenshot review includes empty, loading, findings, structure/no-findings and errors in the existing light theme. Final observed counts and run links belong in evidence/LOG.md, not inferred from test definitions.

## Day 3 runtime verification

`test_instrumentation.py` covers request lifecycle, IDs, normalized routes, privacy, concurrent contexts, cancellation/cleanup, streaming/send failures, background context closure, collector failure, capacity and SQL sanitization/cache bounds. `test_instrumentation_postgres.py` uses the explicitly opted-in disposable PostgreSQL database to verify cursor association/order/failure, concurrent sync and async requests, capacity, background SQL exclusion, fail-open behavior, duplicate registration/removal and opt-in source metadata. Existing Day 1/2 tests are unchanged. `scripts/benchmark_instrumentation.py` is a read-only, reproducible experiment, not a timing assertion in CI. See RUNTIME.md and recorded evidence for measured values and limitations.
