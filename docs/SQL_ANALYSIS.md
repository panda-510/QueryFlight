# Static PostgreSQL SQL analysis

Direct API callers must use [local action headers](SECURITY.md#inbound-management-contract), including `X-QueryFlight: 1` for POST and DELETE. The dashboard supplies them.

The static analyzer is database-independent. Optional schema context and [estimated plans](EXECUTION_PLANS.md) use separate authorized operations. It parses supplied SQL without executing it, connecting to a target, running EXPLAIN, saving query history or calling external services. Use synthetic examples; the response contains submitted literals in AST fragments and is not a redaction service. Local Compose binds only to loopback.

## Execution flow and boundaries

`frontend/src/pages/analyzer.tsx` uses a locally bundled CodeMirror SQL editor and `frontend/src/lib/analysis-api.ts` to POST JSON to `/api/analysis/sql`. Editing invalidates prior results and cancels the browser request. Cancellation does not interrupt an already running server worker; its time limit still applies.

`backend/app/analysis/router.py` bounds and validates the request, then runs `worker.py` through a thread so the ASGI event loop remains available. A fresh spawned process parses each request. Two nonblocking slots per application process limit concurrent analyses. A five-second worker deadline terminates timed-out work; cleanup may add up to two seconds. There is no persistent worker queue, database dependency or background job system.

`parser.py` uses pinned SQLGlot 30.40.0 with the PostgreSQL dialect and bounds token/AST complexity. `structure.py` reports query blocks, CTE references, syntactic columns, joins and column equality relationships, clauses and a serializable AST. These relationships are not foreign-key or full-lineage proof. `fingerprint.py` copies the AST, replaces string/numeric/Boolean literals with typed placeholders, removes comments, normalizes unquoted identifier case, and hashes the version plus normalized representation with SHA-256. Quoted identifiers, NULL, aliases, operators and structure remain meaningful. Fingerprints are not executable SQL, anonymization guarantees or proofs of semantic equivalence.

`rules.py` contains individually callable deterministic rules. `service.py` combines structure, fingerprints, findings and explicit limitations into Pydantic models. Future runtime analysis should be a separate verified result source; this endpoint does not implement it.

## Contract

Request: `POST /api/analysis/sql`, `Content-Type: application/json`, body `{"sql":"SELECT id FROM orders WHERE id = 1"}`. Only the `sql` field is accepted. The OpenAPI contract is available locally at `/docs` and `/openapi.json`.

Successful response fields: `dialect`, `engine_version`, `fingerprint_version`, `fingerprint`, `normalized_sql`, `structure`, `findings`, `verification_status`, `limitations`. Structure includes `query_type`, table references with aliases and relation/CTE classification, column references, CTEs, subqueries, query blocks and AST. Blocks expose projections, tables, columns, join conditions/USING/equalities, WHERE/filter predicates, aggregates/windows, GROUP BY, HAVING, ORDER BY, LIMIT and OFFSET.

Findings include `rule_id`, title, severity, category, explanation, evidence, SQL fragment, optional parser token location, recommendation, certainty (`structural` or `potential`) and `verification_status: not_runtime_verified`. Several occurrences can share a rule ID. Locations are optional token anchors, not complete expression spans; generated finding fragments are limited to 2,048 characters.

Errors use `{code, message, location?}` with no echoed request or parser traceback. HTTP 413: byte limits; 415: content type; 422: invalid request, parse failure, unsupported statement, statement count or complexity; 503: capacity/worker failure; 504: timeout. Responses use `Cache-Control: no-store`. SQLGlot fallback logging is disabled to avoid logging SQL.

| Bound | Limit |
|---|---|
| Raw JSON body | 65,536 bytes |
| SQL string | 32,000 characters and 32,000 UTF-8 bytes |
| Token count | 4,000 |
| Parenthesis / AST depth | 40 |
| AST nodes | 2,000 |
| Findings | 100; larger requests fail explicitly |
| Statements | Exactly one; trailing semicolons/comments permitted |
| Worker concurrency | Two per application process; no queue |
| Worker deadline / browser timeout | 5 seconds / 10 seconds |

Supported roots: SELECT, UNION/INTERSECT/EXCEPT, INSERT, UPDATE, DELETE, including supported CTE/nested/window/PostgreSQL constructs. DDL, command fallback and other roots are rejected. SQLGlot is a permissive parser/transpiler, not the PostgreSQL server validator: successful analysis does not establish validity against a schema or PostgreSQL version.

## Rule catalog

| ID | Observation | Certainty / severity | Conservative exclusions and caveats |
|---|---|---|---|
| QF001 | Wildcard SELECT projection | Structural / low | Direct `*` or `alias.*`; excludes `COUNT(*)` |
| QF002 | Potential Cartesian join | Potential / medium | Implicit comma join or ON TRUE without WHERE; excludes explicit CROSS, NATURAL, USING and blocks with WHERE. SQLGlot normalizes a bare JOIN without ON to CROSS, so this unsupported PostgreSQL syntax is not distinguished from explicit intent |
| QF003 | UPDATE/DELETE without WHERE | Structural / high | No claim about affected row count; other clauses and database behavior matter |
| QF004 | Literal LIKE/ILIKE starts with `%` or `_` | Potential / medium | Explicit ESCAPE and parameter patterns excluded; specialized text/trigram indexes may help |
| QF005 | DISTINCT over only scalar aggregate projections, no GROUP BY | Structural / low | At most one row; excludes DISTINCT ON, grouped results and windows; does not warn on ordinary valid DISTINCT |
| QF006 | Function/expression on a WHERE column | Potential / medium | Excludes Boolean connectors, subquery predicates, constants-only functions and aggregates; expression indexes and planner transformations can make it appropriate |
| QF007 | Literal OFFSET ≥10,000 | Potential / medium | A heuristic, not a measured cost; stable keyset ordering may be appropriate |

No findings does not prove a query valid, safe or fast. No benchmark, improvement percentage, index existence, runtime verification, N+1 detection, automatic rewrite or plan recommendation is claimed.

## UI and verification

Open `/analyzer`, choose a synthetic example or type SQL, then Analyze SQL. Results show versioned fingerprints, expandable query structure/AST and findings grouped by severity with expandable evidence. All assets are local. Check both themes and keyboard focus. See the [browser audit](../evidence/acceptance/f.md).

Backend tests: `cd backend && uv run --frozen pytest -q`. PostgreSQL regressions: `docker compose --profile test run --build --rm test`. UI: start Compose, then `cd frontend && npm run test:e2e`. Tests cover AST extraction, PostgreSQL constructs, fingerprint invariants, each rule's positive/negative cases, CTE scope, request bounds, real spawned worker results, busy/timeout/cleanup behavior and API contracts. Browser tests distinguish real API analysis/errors from deliberately intercepted loading/busy/stale-response scenarios. Actual results and screenshots are recorded in `evidence/LOG.md`.
