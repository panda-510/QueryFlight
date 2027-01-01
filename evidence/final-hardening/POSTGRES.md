# PostgreSQL and SQL acceptance notes

Review base 8940c85. The follow-up report rated SEC05 medium and supplied no DI severities. Ratings below are independent assessments. This pass used source inspection and isolated parser tests. Database assertions require the separate disposable PostgreSQL run. No source connection was used in this pass.

| Finding | Assessment and decision | Regression coverage in backend/tests |
|---|---|---|
| QF-SEC-05 | High. External preflight admitted partitioned parents but checked only the named relation. Ordinary inheritance and partition leaves could also reach recreation. Reject nonordinary relations and either side of a pg_inherits edge in app/plans/router.py and app/sandbox.py. Continue catalog inspection. Reject invalid and unready indexes during planning. No observed data exposure is claimed. | test_database_integration.py · test_inheritance_excluded_from_planning_and_recreation covers four relation shapes, leaf RLS and ordinary control |
| Column grants | Medium. Table-level checks missed standalone column write grants. app/database_integration.py additionally checks effective INSERT and UPDATE on any column. Read-only sessions remain required. | test_column_write_grant_is_rejected, two cases |
| SQL ordinals | Medium. Binding a literal position changes PostgreSQL sort or grouping semantics. app/plans/eligibility.py rejects positional ORDER BY and GROUP BY before binding for planning and trials. Use named columns. | test_plans.py · test_ordinals_are_not_rewritten_as_constants and test_named_order_retains_bound_pagination |
| Plan error classification | Low. All non-timeout database errors returned 503. app/plans/router.py maps common SQL syntax, grouping, reference and type errors to sanitized 422. | test_inheritance_excluded_from_planning_and_recreation checks missing column and omission of its name |
| Partial foreign-key actions | Medium. Recreating column-specific SET NULL as a whole-key action changes semantics. app/sandbox.py rejects this arrangement. | test_column_specific_delete_action_is_not_silently_changed on PostgreSQL 15+ |

## Verification and limits

From backend, pytest on tests/test_plans.py filtered by "ordinal or named_order" before correction produced three failures and one positive control pass. The generated sort key was a bound parameter even for ORDER BY 1. After correction the entire file passed (20). Seven tests in tests/test_database_integration.py were skipped without the explicit PostgreSQL environment. Ruff lint passed on six touched Python files after formatting. Refer to the parent verification record for database results.

The [profile policy](../../docs/DATABASE_INTEGRATION.md) deliberately rejects role membership, even NOINHERIT, and checks effective privileges including grants via PUBLIC. Use a dedicated restricted login and isolated schema without effective CREATE permission. Container localhost refers to the container. Use a reachable lowercase DNS alias with hyphens, one verified IPv4 destination and a matching certificate with trusted CA for remote hosts.

Catalog discovery does not imply plan or sandbox eligibility. [Recreation](../../docs/DATABASE_SANDBOX.md) accepts UUID columns subject to default checks. JSONB, arrays, custom enums, CHECK constraints, GIN and covering indexes are outside this recreation subset. Select all required same-schema parents. A successful static SQL parse cannot guarantee PostgreSQL semantic validity. Use stable development schemas without concurrent DDL during trials.
