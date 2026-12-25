# QueryFlight engineering instructions

Build a local-first, deterministic API/SQL performance laboratory. No runtime LLM or external AI API keys. Target FastAPI, SQLAlchemy 2 and PostgreSQL; SQLite stores local metadata only.

- Read `docs/PRODUCT.md` for scope, `docs/ARCHITECTURE.md` for boundaries, `docs/UI.md` for frontend, `docs/PLAN.md` for milestones, and `docs/TESTING.md` for verification.
- Inspect code and Git state first; preserve user changes. Never reset, force-push, commit secrets or commit directly to `main`. Use one feature branch per milestone. Ask before pushing, merging or publishing unless the owner has already explicitly authorized that action for the active milestone.
- Implement a working vertical slice; no fabricated metrics, tests, screenshots or evidence. Report incomplete features honestly.
- Use typed contracts, bounded inputs, timeouts, explicit errors and reproducible experiments. Never execute arbitrary user SQL or connect to production databases in a hosted demo.
- Run relevant tests, lint and build before commits. Use Conventional Commits with specific subjects and explanatory bodies when helpful.
- Apply the repository `performance-verification` skill for benchmark changes and `ui-review` for frontend changes. Record actual Codex capabilities and workflows in `evidence/LOG.md`; do not invent model names or outputs.
- Follow the strict 20-day roadmap in `docs/PLAN.md`: Day 15 freezes the accepted MVP and public contracts. Five release milestones remain after the freeze. Day 15 is the final feature freeze. Days 16–20 are reserved for QA, security/performance verification, packaging, documentation and submission only. Day 20 is the absolute internal deadline; there is no extension or contingency buffer.
- Preserve the accepted P0 workflows. Defer unimplemented P1 and P2 work. Do not expose incomplete functionality or sacrifice security, correctness or usability. Report schedule risks immediately; request approval before reducing mandatory scope. Avoid speculative abstractions and unnecessary dependencies.
- The owner approved Day 16 UI consistency, UX, frontend state management, confirmed compatibility fixes, guided onboarding, navigation, connection management, local workspace persistence, saved API approvals and associated security and regression coverage only. Preserve the API-only multi-IPv4 exception and single PostgreSQL pin. Preserve database isolation, local origin protections and credential privacy. The Day 16 branch and draft PR are authorized. Require separate approval to merge. Stop before Day 17.
