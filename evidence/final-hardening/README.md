# Final security and developer integration acceptance

Base develop 8940c857ee9506e06535433b22b26dbabb2d5bab, following merged PR 21. This cycle is separate from the unfinished Day 19 documentation tree. [Initial plan](PLAN.md) preceded edits. The subsequent owner report supplied the eight original security ratings. DI severities were unspecified. Reproduction means confirmation of the relevant failure mechanism. It does not imply that every reported payload, timing or disclosure was independently observed.

[Host and boundary controls](HOST.md) · [PostgreSQL](POSTGRES.md) · [Instrumentation](TRACING.md) · [Import](IMPORTS.md) · [Cleanup](CLEANUP.md) · [Measured workloads](PERFORMANCE.md)

## Findings

14 confirmed defects, three partial findings, four intentional restrictions and two architectural limitations. No entire finding classified as false positive or unreproduced. All 17 actionable entries received corrections. Release disposition depends on the final head, required CI and review. No approval is implied.

| SEC | Reported → assessed | Classification and evidence on the baseline | Narrow correction and verification |
|---|---|---|---|
| 01 | High → High | Confirmed. The stream parser reached the unconfigured plan handler even for a foreign request. That test used no DB. | [Policy](../../backend/app/local_policy.py) rejects before dispatch. [Tests](../../backend/tests/test_local_policy.py) distinguish 403 from 415. Packaged legitimate plans passed. |
| 02 | High → High | Confirmed. Host, Origin and Fetch Metadata protected a subset of routes. Trace retrieval accepted foreign headers. No actual rebinding or customer data used. | Factory middleware covers mounts, static files and API. Registered API operations tested with rejected origins. Separate routers keep their own guard. |
| 03 | Medium → High | Confirmed. Headerless verify reached profile logic and cancellation reached job lookup. No live unauthorized cancellation attempted. | Unsafe verbs require a local action header independently of body, job or profile. Database and cancellation tests, including valid lifecycle controls, passed. |
| 04 | Medium → Medium | Confirmed missing frame, CSP, referrer and sniffing controls. | [Factory](../../backend/app/main.py) and middleware cover normal and error responses. Per-response editor style nonce and hashed same-origin Swagger initializer. Both [browser submissions](../../frontend/tests/foundation.spec.ts) passed. |
| 05 | Medium → High | Confirmed preflight gap by source. The prior test did not establish safety for descendants. No actual compromise claimed. | [PostgreSQL tests](../../backend/tests/test_database_integration.py) deny partition parent, RLS and GIN leaf, ordinary parent and child. Plain table control works. Reject column writes and partial foreign key replay too. |
| 06 | Low → Low | Confirmed cache omission on profile and trace responses. | API, schema and error responses use no-store, including unhandled 500. Asset behavior tested separately. |
| 07 | Low → Low | Partial. Compose lacked runtime restrictions. UID 10001 was already present. | [Compose](../../compose.yaml) and [image](../../Dockerfile) enforce non-root, read-only, limited runtime. See runtime inspection below. |
| 08 | Low → Low | Partial. Empty CA directory reproduced. IndexedDB failure skipped preference removal but did not redirect successfully. | Last certificate disposal, error reporting and independent store cleanup. [CA test](../../backend/tests/test_onboarding.py) and [browser fault test](../../frontend/tests/workspace.spec.ts) pass. Native hard kill remains a risk. |

| DI | Classification · assessment | Evidence, root cause and disposition |
|---|---|---|
| 01 | Confirmed · medium | Host-owned app namespace hid top-level imports. Relative internals and checkout-root imports passed with an independent app package. |
| 02 | Confirmed · medium | Sanitized subprocess lost the checkout context. Explicit worker cwd passed the root import regression without inheriting environment secrets. |
| 03 | Confirmed · medium | Redaction conflated quoted shapes. Locally keyed digests distinguish names, retain private displays and group changing values. Quoted groups are process-local. |
| 04 | Intentional · low | Long and utility statements omitted text and fingerprint. Keep 4,096-character bound and preserve event timing and status. |
| 05 | Confirmed · low | Symlink spelling and dependency frames affected attribution. [Frame and fingerprint tests](../../backend/tests/test_instrumentation.py) verify canonical containment, exclusions and privacy. |
| 06 | Architectural · informational | Independent in-process collector works. There is no external trace receiver, cross-worker state or non-PostgreSQL adapter. Use one worker. |
| 07 | Intentional · high if relaxed | Privileges are effective grants. Actual standalone membership, PUBLIC create, missing SELECT and column-level write cases failed closed. Restrict the development reader. |
| 08 | Intentional · high if relaxed | Non-loopback TLS verification, canonical DNS aliases and one PostgreSQL address remain required. The Docker service alias passed verified TLS. No independent remote-host certification. |
| 09 | Intentional · medium if ignored | Composite rich fixture with UUID default, array, enum, JSONB, CHECK, GIN and INCLUDE refused. Ordinary relationships tested separately. Never drop source semantics. |
| 10 | Confirmed · medium | Positional sort/group expressions became constants. [Eligibility](../../backend/app/plans/eligibility.py) requires named keys. [Real database](../../backend/tests/test_plans_postgres.py) returned 422 for ordinal and empty IN. Missing column errors sanitized. |
| 11 | Partial · medium | Local 3.1 reference annotations and reserved header compatibility fixed. OAuth exchanges, multipart and more than 100 operations stay unsupported. [Limits](../../backend/tests/test_onboarding.py) retained. |
| 12 | Confirmed · medium | Postman read disabled Content-Type again. Parse active headers only. Enabled type takes precedence. Reject invalid declared JSON. |
| 13 | Confirmed · low | Surrounding whitespace broke registration lookup. Trim pairs and reject empty fields and duplicate origins. Validate destination and pin as before. |
| 14 | Confirmed · low | Case and whitespace broke JSON dispatch. [Parser tests](../../backend/tests/test_import_contract.py) and local policy controls cover normalization and refusal. |
| 15 | Architectural · informational | HTTPS custom trust upload is absent by design. Use a chain trusted by the runtime. No private HTTPS CA exchange attempted. PostgreSQL CA handling remains separate. |

## Acceptance ledger

Each row groups the corresponding numbered requirements in the embedded report. Different controls exercise different layers. The independently authored HTTP host, isolated PostgreSQL profile and packaged controls are separate. No external process claims automatic dashboard visibility.

| Workflows | Expected | Observed | Source |
|---|---|---|---|
| 1–4 | Start clean, ready, initialize workspace | New project and private generated configuration, healthy Compose, responsive dashboard and encrypted workspace tests passed | [browser](../../frontend/tests/workspace.spec.ts) |
| 5–8 | TLS profile, discovery, static and estimated SQL | Verified read-only fixture, external estimate, unsupported cases refused | [database](../../frontend/tests/database.spec.ts) |
| 9–13 | In-process attribution and findings | PostgreSQL 16.14 host, five lazy calls vs one joined, separate repeated and slow findings | [host](HOST.md) |
| 14–16 | Empty recreation, generation, index rollback | Commerce lifecycle passed. Before and after source digest matched. Million-row control passed separately. | [measurements](PERFORMANCE.md) |
| 17–23 | Import, manual requests, parameters, headers, authentication and methods | OpenAPI and Postman exercised. Independent bearer host received 16/16 requests across seven methods. Basic, API key and confirmed CRUD covered by separate fixture controls. | [host](HOST.md), [CRUD](../../backend/tests/test_crud_http.py), [HTTP](../../backend/tests/test_http_benchmark.py) |
| 24–28 | Percentiles, throughput, errors, CLI and policy exits | CLI smoke and checkpoint passed. Healthy, regressed, corrected controls each returned 0/5/0. CI status belongs to the PR. | [measurements](PERFORMANCE.md) |
| 29–32 | Resume, revoke, restart, clean up | Saved a fixture alias, restarted app, found it, revoked, restarted again and verified absence. No configured secret detected in SQLite main file. Temporary mount empty. | [cleanup](CLEANUP.md) |

## Verification and remaining limits

- Baseline without opt-ins 395 passed, 54 skipped. Final documented 4 GiB test budget with all three large flags enabled yielded **485 passed, zero failed or skipped**, one Starlette TestClient deprecation warning. Ruff lint and format passed. See [commands](../../docs/TESTING.md).
- The first middleware edit broke standalone LocalRoute checks. Two failures led to shared rejection logic. An initial test enumerator assumed every FastAPI router had a path. It now exercises OpenAPI operations plus explicit mounted and asset controls.
- The first CSP blocked editor styles in four browser checks. A scoped nonce fixed them. A separate mobile focus failure passed three unchanged isolated repeats and two subsequent full runs. Cause unconfirmed. Final packaged Chromium **81 passed, one skipped**. The duplicate mobile database lifecycle is exercised at mobile width inside the desktop case. Separate commerce acceptance **one passed**. ESLint, TypeScript and production build passed with the existing chunk advisory. No separate frontend unit-test script or suite was located in this checkout.
- Runtime inspection showed UID 10001, CapEff zero, NoNewPrivs 1, read-only root, 64 MiB tmpfs, 2 CPUs, 1 GiB, 256 PID limit, /data mode 700, SQLite 600, source 644. Mounted sandbox space and fixture CA were read-only. Both new Compose projects were stopped, their seven verified test volumes removed, and zero labeled containers, volumes or networks remained. Existing projects were excluded.
- npm audit reported zero advisories. pip-audit checked 30 active distributions from the frozen export and reported none. These are point-in-time dependency checks, not a container layer audit. detect-secrets candidates were reviewed as fixture values, synthetic settings, cache signatures, CI metadata or digests. No live secret identified. No new browser capture committed.
- The independent reviewer repeated inbound checks and examined the corrected diff. GitHub reviewer approval and human usability acceptance are separate and unconfirmed. The feature freeze and deadline remain unchanged. No release action authorized.
