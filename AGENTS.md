# QueryFlight engineering instructions
Build a local-first, deterministic API/SQL performance laboratory. No runtime LLM or external API keys. Target FastAPI, SQLAlchemy 2 and PostgreSQL only.
- Read docs/PRODUCT.md for scope, ARCHITECTURE.md for boundaries, UI.md for frontend, PLAN.md for milestones and TESTING.md for verification.
- Inspect existing code and git status first; preserve user changes. Never reset, force-push or commit secrets. Use one feature branch per milestone; never commit directly to main. Ask before pushing, merging or publishing.
- Implement a working vertical slice; no fabricated metrics, tests, screenshots or evidence. Report incomplete features honestly.
- Use typed contracts, bounded inputs, timeouts, explicit errors and reproducible experiments. Never execute arbitrary user SQL or connect to production databases in hosted demo.
- Run relevant tests, lint and build before commits. Use Conventional Commits with specific subjects and optional explanatory bodies.
- Use $performance-verification for benchmark changes and $ui-review for frontend changes. Record actual Codex usage in evidence/LOG.md; do not invent model names or outputs.
- Keep docs current and stop adding features after day 8 unless required for release correctness.
