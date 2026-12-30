# Pre-release acceptance record

**Current checkpoint** · PR 22 merged at `123c242` with the approved `07b5568` tree. [Final hardening](../evidence/final-hardening/README.md) supersedes earlier suite totals. The [90-capability audit](../evidence/acceptance/README.md) covered `8940c85` only. Earlier PR status and pending-work notes below are historical.

## Prior review records

The hardening branch starts at the Day 18 merge `ffb147b`. Implementation and regression tests are in `ad96fe5b4e5a3bbd18192d9bfe137d7f62fded80`. The [reproduction procedure](TESTING.md#disposable-commerce-acceptance) uses only disposable local fixtures. Day 19 packaging, licensing and release decisions remain separate. Check the draft PR for final-head CI. The independent reviewers were Codex sessions, with no external human sign-off.

## Defect register

Environments used below are Docker Desktop on macOS ARM64 with PostgreSQL 17.12 Linux ARM64 (PG17), native PostgreSQL 16.14 on macOS (PG16) and packaged Chromium at 1440×1100 and 390×844 (UI). All closed code findings were corrected by `ad96fe5`. References A–F identify the review passes below.

| ID and severity | Environment and steps | Expected and observed behaviour | Cause and correction | Regression and independent disposition |
|---|---|---|---|---|
| QF-R01 P0 | PG17, preview customers, products and orders with serial keys and now() | Expected three eligible tables. All three were rejected | Any non-identity default blocked preview. Classify bounded catalog tags, rebuild owned serials locally and disclose omitted values | test_orm_defaults_are_classified_without_replay and commerce.acceptance.ts. A reproduced 0/3, D and fresh review verified 3/3. Closed |
| QF-R02 P1 | PG16, preview text_pattern_ops, COLLATE "C", UNIQUE INCLUDE or UNIQUE NULLS NOT DISTINCT | Expected refusal. Preview silently accepted semantics missing from reconstructed DDL | Catalog checks skipped backed indexes and missed collation and operator class differences. Validate before excluding constraint-backed indexes | Same ORM test. D independently verified all rejection cases. Closed |
| QF-R03 P1 | PG16, create standalone unique index on keyed(code), then FK from refs(k) | Expected a usable target key. Preview lost the unique index | An FK also populates conindid. Identify local primary and unique constraints only, build all indexes before adding FKs | ORM test and D's two-database recreation with refs before keyed. Verified FK target and empty tables. Closed |
| QF-R04 P1 | UI, plan orders, change main SQL to customers, then change plan SQL | Expected old plan to clear. Old scan stayed beside new text | Independent editor state survived edits. Both inputs share SQL and clear previous results, errors and pending work | plans.spec.ts. C reproduced on both widths, fresh reviewer reran both widths. Closed |
| QF-R05 P2 | UI, switch external to demo and back while schema response is delayed | Expected analysis to be enabled. Checking schema stayed disabled | Aborting a request bypassed loading reset. Clear busy state and close plan on context change | plans.spec.ts delayed response regression. C reproduced, fresh reviewer passed. Closed |
| QF-R06 P2 | UI, disconnect in a second tab and request a new external plan | Expected stale profile and observations to clear. Server returned 409 while earlier results remained | Analyzer retained the initial status snapshot. Invalidate on schema or plan conflict and prompt reload | C reproduced with actual disconnect, fresh reviewer reran controlled 409 regression. Closed for rejected requests. No live cross-tab subscription |
| QF-R07 P2 | PG17 and UI, inspect a parallel-aware sequential scan under Gather | Expected parallel detail. UI showed only Seq Scan | View ignored parallel-aware flag. Label parallel sequential scans and show planned workers | Fresh commerce workflow checked parallel label against PostgreSQL JSON. Closed |
| QF-R08 P3 | macOS loopback, stop the HTTP service with a job active | Expected shutdown attribution. Cancellation reason can read operator | Graceful shutdown shares the operator cancellation path. No fix in this change | E observed four cancelled, eight unstarted and released resources. Open diagnostic limitation, no throughput or cleanup discrepancy observed |
| QF-R09 P3 | Read the compatibility section after the code fix | Expected accepted defaults documented. Earlier text excluded every default | Earlier contract described the previous behaviour. Updated in this documentation change | Fresh reviewer identified the mismatch. See [current contract](DATABASE_SANDBOX.md#schema-compatibility-contract) |
| QF-R10 P2 | Docker Desktop, enable database-demo with only README settings | Expected a working fixture. external-db exited 1 | Testing instructions omitted fixture owner and reader setup. Linked the CI generator and documented profile setup here | F reproduced and recovered with CI configuration. Corrected documentation |
| QF-R11 P3 | Compare README and runtime introduction with actual persistence and trace behaviour | Expected current capabilities. Text described ephemeral collections and pre-Day 5 functionality | Obsolete historical claims. Updated both documents here | F identified the mismatch. Workspace browser tests cover restored public templates and discarded private inputs |

## Evidence and interpretation

The owner reported one PostgreSQL execution with 15 matches, estimate 11 and elapsed time 35.439 ms. That was a different database. No owner database was accessed. The separate [fixture](../scripts/acceptance-store.sql) has 100,000 customers, 10,000 products and 1,000,000 orders. Independent PostgreSQL and the authorized UI agreed on Gather, estimated 10 rows and total cost 13,562.33 planner units. The independent reviewer counted 10 matches. Source planning used estimated EXPLAIN only.

Static analysis needs no connection. Connecting a reader does not grant planning authorization. Select the external context and explicitly authorize planning on the trusted profile. Schema analysis reports the matching status indexes and two foreign key observations. Estimated planning suggests testing orders(customer_id) after correlating estimated output with the catalog. These are investigation prompts, without automatic DDL or a promised speedup. Duplicate observations live in schema analysis. Database Explorer still lists individual indexes. See [bounds and exclusions](DATABASE_INTEGRATION.md#reading-index-observations).

The browser connected over verified TLS, discovered all three tables, ran static and schema checks, compared plan estimates, previewed five constraints and five indexes, created the sandbox and generated 11,100 synthetic rows. The standalone experiment confirmed rollback. Paired Scale Lab trials checked equivalent output and cleanup. Two further baseline-only runs were imported for the largest-scale execution budget. The 1,000 ms absolute smoke budget passed. The UI deleted the sandbox and removed the temporary profile.

| Synthetic orders | Matches | Baseline samples in ms | Indexed samples in ms | Independent repeat medians in ms |
|---:|---:|---|---|---|
| 1,000 | 1 | 0.021, 0.023, 0.023 | 0.003, 0.003, 0.002 | 0.028 → 0.003 |
| 10,000 | 10 | 0.209, 0.217, 0.208 | 0.007, 0.006, 0.006 | 0.213 → 0.006 |
| 100,000 | 10 | 2.111, 2.104, 2.100 | 0.008, 0.007, 0.007 | 2.643 → 0.007 |

One warm-up and three measurements per arm. Baseline ran first. PostgreSQL chose sequential scans before the index, then an index scan at 1k and bitmap heap scans at 10k and 100k. Cache effects, planner statistics and small samples limit interpretation. Largest combined sandbox size here was 110,100 rows. The source exceeds the one-million aggregate dataset cap. The separate simple-table million-row tests ran with a 4,096 MiB allowance. No production prediction follows.

Both the lead and fresh reviewer independently obtained the same before and after SHA-256 for the synthetic source rows, counts, schema, constraints, indexes and sequence state.

`8782a26e52d822d06f0b1dc9efcc60a1c96189214e0e106870d1b7a176f46af1`

Only the isolated fixture harness used owner access for setup and verification. QueryFlight used the restricted reader. The catalog path never transfers literal values or sequence state to the browser.

## QA passes

- **A, PostgreSQL** reproduced rejection under a read-only transaction and tested an independent identity-column control through generation, rollback, deletion and three scales. This was an internal-manager control.
- **B, backend** inventoried 59 OpenAPI operations on 56 paths and five mounted demo GETs. 348 focused tests passed. An independent loopback receiver counted 306 completions including six warm-ups over healthy, degraded and corrected CLI trials. Gate exits were 0, 5 and 0. The initial socket restriction and stdin worker-launch problem were resolved in the harness. This inventory does not certify each endpoint manually.
- **C, frontend** completed 71 packaged tests with one duplicate lifecycle skip on the original branch and reproduced QF-R04–06 before hitting a session usage limit. The lead and fresh reviewer verified corrections.
- **D, security** ran 167 focused tests and reviewed 966 reachable blobs in 123 prior commits. One synthetic redaction fixture matched. No real credential was identified. A new PG16 TLS 1.3 cluster rejected a wrong password, CA and hostname, unavailable server and a writer role. DDL and DML were denied with SQLSTATE 25006. A database stop during metadata access returned sanitized 503 and recovered after restart. Stale and inactive profiles returned 409. Independent candidate verification rejected four unsafe defaults and confirmed unchanged rows, attributes, constraints, indexes and sequences. A fresh target identity sequence remained uncalled.
- **E, reliability** ran 108 focused tests. [HTTP evidence](../evidence/release-qa/http-10000.json) and [resource sample](../evidence/release-qa/resources-10000.json) record 10,000 two-byte GETs with four workers, no warm-ups and a 30-second timeout on macOS ARM64. The receiver counted 10,000 HTTP 200s over 3.233 measured seconds, about 3,093/s with p95 2.36 ms. Client peak RSS was 79.1 MiB and CPU 88.09% of one core. Four connections closed and zero workers remained. Concurrent launch, operator cancellation, shutdown, deadline and 12 forced TCP resets released permits. Two subsequent 12-request runs succeeded.
- **F, installation** retried after an initial usage limit. Fresh clone on ports 8063/5563, Compose 5.1.4 with 11 cached steps, private 0600 configuration, three healthy services, frozen Python 3.12.16 CLI, gate replay 0/5. Live CLI checked 100 GETs without failures. Independent FastAPI and SQLAlchemy integration captured one sanitized trace without the bound value. The reviewer reproduced QF-R10 and QF-R11. With CI fixture settings, two packaged checks covered TLS onboarding and independent API authorization, import, benchmark and gate. OpenAPI URL, JSON, YAML and Postman previews each listed two operations. Five prepared internal-network checks passed after restart.
- **Independent final review** used a fresh context and a detached clone of ad96fe5 with reused caches. Five services became healthy. The commerce test passed in 18.5 s. Ten desktop/mobile Analyzer and plan tests passed, two targeted sandbox tests passed with 24 unrelated deselected. The reviewer checked screenshots, focus, overflow, source permissions and preservation. No P0 or P1 was found in the reviewed diff. QF-R09 was flagged for documentation.

## Lead verification and limits

- Complete backend suite with all three optional large controls enabled passed 444, zero skipped. One existing Starlette TestClient warning remains. The previous attempt had 443 passes and one duplicate fixture index name. PostgreSQL-generated test index names resolved the collision.
- Packaged Chromium passed 73 with one intentional skip. The database-only lifecycle executes once on the shared sandbox, including a mobile viewport check. The separate packaged commerce test passed in 16.9 s. Vite passed 30 selected Analyzer, navigation, plans and workspace checks. Ruff lint and format, ESLint, TypeScript and production build passed. The Vite chunk advisory remains.
- Automated negatives covered invalid syntax and injection, hostile defaults, denied writes, bad imports, redaction, DNS changes, HTTP 429s, request timeouts, benchmark cancellation, refresh during work, concurrent jobs, storage and row bounds, partial creation, interrupted generation and verified deletion. Some failure paths use fault injection. No destructive crash of the Docker daemon was attempted.
- CLI checks exercised 0, 2, 3, 4 and 130. HTTP and SQL controls returned 0, 5, 0. The degraded HTTP control had 100% errors. Lazy loading used six queries and eager loading used two for equal five-order results.
- A fresh local clone used the README generator and alternate loopback ports 8060 and 5560 because the defaults were occupied. The Docker build, readiness, shop, frozen uv sync, CLI 0.1.0, status and SQL analysis passed. After stop and no-pull restart readiness passed. Recorded budget replay returned 0 and 5. Another project with both networks internal started without build or pull and returned HTTP 200 for the shell, readiness, orders, instrumented eager route and trace retrieval. This verifies prepared operation, not cold offline installation.
- The lead scan found no configured secret values in 95,343 bytes of local app logs or in the staged change set. Pattern checks cannot prove absence of all secrets. No production workloads, public load tests, human usability acceptance, Windows, physical mobile or cross-browser certification. Focused agent counts overlap the full suite and must not be added to it.

## QF-R01 deployment follow-up

**Reopened after the initial CI pass, then closed by the live acceptance below.** The prior close applied to the disposable CI environment. A separate developer installation had a different Compose project listening on port 8000. A new browser session and external compatibility API reproduced four default rejections and 0/3 supported tables. The running extractor matched the pre-correction file from ffb147b. Its frontend bundle also predated the changes. The exact old image commit was not labelled.

The app-only replacement used the original project configuration and retained the same three named mounts and running database container IDs. Health passed and the new module hash matched the checkout. An independent read-only diagnostic ran the corrected extractor on the actual catalog and returned 3/3, five constraints and five indexes. Source row, catalog and sequence hashes matched across the deployment. This diagnostic does not certify the reconnected application's browser lifecycle.

The isolated regression now uses exactly three owned serial defaults and a single customer timestamp default, with no order defaults. It checks all four compatibility notes, creation eligibility and the existing complete lifecycle. A separate desktop/mobile negative test checks safe guidance when an old backend supplies a destructive suggestion. No source records, credentials or private screenshots are included.

### R01 live browser acceptance

**Closed for the verified installation.** Packaged Chromium on localhost port 8000 used the reconnected read-only PostgreSQL 17.12 profile with verify-full TLS. The running sandbox module matched 335e361 and the browser loaded index-e5K_QEFG.js. No fixture, source row export or source DDL was used to create the sandbox.

- Preview changed from 0/3 to 3/3 and enabled creation. Three owned integer serials became fresh identities. The timestamp default was omitted. The isolated database started empty. Generation with seed 42 produced 1,000 customers, 10,000 orders and 100 products. Independent catalog checks found three validated primary keys, two validated foreign keys, zero orphan references, five valid ready indexes and three sequences aligned with generated counts.
- Static analysis succeeded. Schema analysis reported two foreign-key reviews and one matching B-tree key group. Estimated EXPLAIN for the customer equality filter returned Gather, 11 estimated rows and 14,543.43 total planner cost units. The candidate was orders(customer_id). No source timing was measured.
- The [standalone experiment](../evidence/release-qa/r01/experiment.png) reported 0.230 ms versus 0.006 ms median execution, 1.835 ms build and 114,688 bytes. Rollback was verified and only the five original sandbox indexes remained.

| Synthetic orders | Total generated | Matched rows on both sides | Baseline median ms | Candidate median ms |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 2,100 | 1 | 0.021 | 0.003 |
| 10,000 | 11,100 | 10 | 0.196 | 0.006 |
| 100,000 | 110,100 | 10 | 2.175 | 0.008 |

Scale Lab verified dataset integrity, result equivalence and cleanup at each point. Three timed samples per side on synthetic data cannot predict production gains. Two separate baseline-only runs produced compatible imports. The [smoke budget](../evidence/release-qa/r01/budget.png) passed at 2.581 ms baseline and 2.148 ms current for the largest scale against a 1,000 ms absolute limit. This checks gate operation only.

Cancellation during third-scale generation left two completed pairs and zero committed rows. No candidate had started at the interrupted point. Two sandbox sequences retained progress as documented. Confirmed clearing reset all three to uncalled at 1. Deletion matched the created sandbox ID, marked the ledger deleted and removed the database from PostgreSQL.

Read-only repeatable-read snapshots matched before creation, after empty creation, after generation and rollback, after scaling and cancellation, and after deletion. Checks covered sorted row hashes for 1,110,000 source rows, public catalog definitions, constraints, indexes, defaults, triggers and sequence states. The earlier pre-reconnection catalog difference was isolated to role grants by excluding that ACL entry in a read-only comparison. No grants were changed by QA. Snapshots verify checkpoints only. Profile-bearing screenshots remain local. Owner confirmation is still required before merge.

## Focused corrections after PR 20

The release-fix branch starts at c53e941. This cycle preserves the feature freeze. Tests used isolated local projects with synthetic records.

| Finding | Cause and correction | Verification |
|---|---|---|
| FIX-01 P1 | The checkpoint omitted explicit confirmation for its 1,000-request trial. Only that trial now adds the flag. The CLI and service still require confirmation. | Actual 999-request runs with and without confirmation both exited 0. At 1,000, omission exited 2 with no traffic. Confirmation exited 0 and all 1,000 completed. |
| FIX-02 P2 | Overview rendered only three fields of the existing summary. Added the order items row using the same component styling. | PostgreSQL and the summary API both returned 12 products, 8 customers, 16 orders and 32 order items. Browser checks also replaced the count with zero to detect a hardcoded display. |
| FIX-03 P2 | The browser sent incomplete labels and policies to a shared rejection handler. The form now keeps invalid drafts editable, identifies fields, explains errors, focuses the first issue and submits only valid values. | Desktop and mobile tests observed zero invalid POSTs and successful budget validation and baseline creation. Checks cover blank and whitespace labels, bad characters, missing limits, range errors, invalid tolerance, lossy decimals, zero and reload after removing a rule. |
| FIX-04 P3 | JSON parsing preceded counter expansion as intended, but syntax failures produced generic messages. Preview and CLI now give fixed guidance without reflecting private inputs. | JSON strings and form values passed CLI preview. Unquoted JSON failed with exit 2. Browser checks retained the invalid text, prevented starting and required confirmation for the corrected write. See [examples](CLI.md#sequence-syntax-in-workload-files). |

A malformed field alone would fit HTTP 422. The existing regression endpoint maps both invalid content and measurement state conflicts through the same HTTP 409 handler. Server validation and the wire contract remain unchanged. Imported files still undergo server validation.

### Measured verification

[CLI checkpoint JSON](../evidence/release-qa/fixes/checkpoint.json) records two local GET /ok runs without warm-ups or injected delay. The fixture had 0.5 CPU and 128 MiB. Independent started and completed deltas matched each trial. Both finished with zero live requests and no errors. These timings describe the local fixture only.

| Requests | Concurrency | HTTP 200 | Measured seconds | Requests/s | p95 ms |
|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 100 | 4.2703 | 23.42 | 45.37 |
| 1,000 | 10 | 1,000 | 4.3243 | 231.25 | 45.16 |

- Docker pytest passed 449 with all three large controls enabled and one Starlette deprecation warning. Ruff lint and formatting passed under the backend configuration. Standard CLI checks passed, including cancellation, SIGINT and exit codes 0, 2, 3, 4 and 130.
- ESLint, TypeScript and production build passed with the existing Vite chunk advisory. Packaged Chromium passed 79 with one intentional duplicate mobile lifecycle skip. The shared database test exercises both viewport sizes. Five targeted browser cases passed within that suite. Vite passed 14 Baselines and foundation cases through a temporary proxy to the isolated backend.
- The separate packaged commerce regression passed against a disposable TLS source. The schema, row, index and sequence digest matched across sandbox creation, scaling, budget evaluation and deletion. The original [live acceptance](#r01-live-browser-acceptance) remains applicable. No source integration or isolation code changed. The owner database was not reconnected for this cycle.
- Independent HTTP and SQL performance controls each returned 0, 5 and 0 for healthy, intentionally regressed and corrected trials. HTTP errors reached 100% in the degraded control. SQL used 2, 6 and 2 queries for equivalent results. The separate healthy base-policy gate passed.

### Packaged browser captures

| Workflow | Before at 1440 px | Corrected at 1440 px | Corrected at 390 px |
|---|---|---|---|
| Demo dataset | [Before](../evidence/release-qa/fixes/before-dataset-1440.png) | [Desktop](../evidence/release-qa/fixes/after-dataset-1440.png) | [Mobile](../evidence/release-qa/fixes/after-dataset-390.png) |
| Public labels | [Before](../evidence/release-qa/fixes/before-labels-1440.png) | [Desktop](../evidence/release-qa/fixes/after-labels-1440.png) | [Mobile](../evidence/release-qa/fixes/after-labels-390.png) |
| Missing thresholds | [Before](../evidence/release-qa/fixes/before-threshold-1440.png) | [Desktop](../evidence/release-qa/fixes/after-threshold-1440.png) | [Mobile](../evidence/release-qa/fixes/after-threshold-390.png) |
| Invalid JSON placeholder | [Before](../evidence/release-qa/fixes/before-sequence-1440.png) | [Desktop](../evidence/release-qa/fixes/after-sequence-1440.png) | [Mobile](../evidence/release-qa/fixes/after-sequence-390.png) |
