# QueryFlight engineering instructions

Build a local-first, deterministic API/SQL performance laboratory. No runtime LLM or external AI API keys. Target FastAPI, SQLAlchemy 2 and PostgreSQL; SQLite stores local metadata only.

- Read `docs/PRODUCT.md` for scope, `docs/ARCHITECTURE.md` for boundaries, `docs/UI.md` for frontend, `docs/PLAN.md` for milestones, and `docs/TESTING.md` for verification.
- Inspect code and Git state first; preserve user changes. Never reset, force-push, commit secrets or commit directly to `main`. Use one feature branch per milestone. Ask before pushing, merging or publishing unless the owner has already explicitly authorized that action for the active milestone.
- Implement a working vertical slice; no fabricated metrics, tests, screenshots or evidence. Report incomplete features honestly.
- Use typed contracts, bounded inputs, timeouts, explicit errors and reproducible experiments. Never execute arbitrary user SQL or connect to production databases in a hosted demo.
- Run relevant tests, lint and build before commits. Use Conventional Commits with specific subjects and explanatory bodies when helpful.
- Apply the repository `performance-verification` skill for benchmark changes and `ui-review` for frontend changes. Record actual Codex capabilities and workflows in `evidence/LOG.md`; do not invent model names or outputs.
- Follow the strict 20-day roadmap in `docs/PLAN.md`: Days 1–14 are merged. Day 15 is the acceptance and freeze milestone, with six days remaining including Day 15. Day 15 is the final feature freeze. Days 16–20 are reserved for QA, security/performance verification, packaging, documentation and submission only. Day 20 is the absolute internal deadline; there is no extension or contingency buffer.
- Prioritize P0. Implement P1 only when the mandatory workflow is reliable and time remains before the freeze. No P2 work during the challenge. Do not expose incomplete functionality or sacrifice security, correctness or usability. Report schedule risks immediately; request approval before reducing mandatory scope. Avoid speculative abstractions and unnecessary dependencies.
- Day 15 authorizes independent acceptance, necessary corrections, publication and merge after all mandatory gates pass. Stop after Day 15 and before Day 16. No post-freeze features without explicit owner authorization. Preserve database isolation, operator target restrictions and credential privacy.
