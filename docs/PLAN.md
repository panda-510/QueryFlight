# Ten-day plan
- Day 1: `foundation` — Understand, Plan, Build. Inspect repository; establish docs, scaffold app and Docker Compose, CI skeleton, seeded demo, UI shell. Verify health and fresh startup.
- Day 2: `sql-analysis-engine` — User-approved replacement: static PostgreSQL parsing, versioned fingerprints, evidence-backed rules, API and SQL Analyzer UI. No runtime tracing or query execution.
- Day 3: follow-up scope requires owner approval; original tracing and runtime analysis remain deferred. Original plan included N+1 candidates and safe EXPLAIN JSON for fixed queries. Show evidence in UI.
- Day 4: `scale` — Build, Test. Implement deterministic dataset generator, bounded scale jobs and progress UI. Verify foreign keys, cleanup and quotas.
- Day 5: `benchmark` — Build, Test. Implement warmup, fixed workloads, percentiles, errors and scale chart. Test reproducibility and invalid inputs.
- Day 6: `experiments` — Build, Test. Implement allowlisted index experiment and eager-loading comparison with matching workload and actual results.
- Day 7: `baselines` — Build, Automate. Implement baseline compatibility and thresholds, CLI or CI regression check if feasible; add integration tests.
- Day 8: `ui-polish` — Review, Test. Run Playwright journeys and screenshot review; fix accessibility, responsiveness, empty/error states. Freeze features.
- Day 9: `release` — Document, Ship. Prepare README, release notes, deployment configuration and public demo with bounded fixtures. Verify fresh clone and hosted smoke test if credentials available.
- Day 10: `final-audit` — Review, Document, Automate. Audit security, tests, evidence and PRs; fix blockers only. Verify release and submission links in clean browser. Do not publish without approval.
Cut P1 features first if behind. Day 8 feature freeze. Day 9–10 release and verification.
