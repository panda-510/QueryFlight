# QueryFlight engineering instructions
Build a local-first, deterministic API/SQL performance laboratory. No runtime LLM or external API keys. Target FastAPI, SQLAlchemy 2 and PostgreSQL only.
- Read docs/PRODUCT.md for scope, ARCHITECTURE.md for boundaries, UI.md for frontend, PLAN.md for milestones and TESTING.md for verification.
- Inspect existing code and git status first; preserve user changes. Never reset, force-push or commit secrets. Use one feature branch per milestone; never commit directly to main. Ask before pushing, merging or publishing.
- Implement a working vertical slice; no fabricated metrics, tests, screenshots or evidence. Report incomplete features honestly.
- Use typed contracts, bounded inputs, timeouts, explicit errors and reproducible experiments. Never execute arbitrary user SQL or connect to production databases in hosted demo.
- Run relevant tests, lint and build before commits. Use Conventional Commits with specific subjects and optional explanatory bodies.
- Use $performance-verification for benchmark changes and $ui-review for frontend changes. Record actual Codex usage in evidence/LOG.md; do not invent model names or outputs.
- Follow the strict 20-day roadmap in docs/PLAN.md: Days 1–5 are merged; Day 6 is the current milestone, with 15 days remaining including Day 6. Day 15 is the final feature freeze; Days 16–20 are for testing, security/performance verification, packaging, documentation and release/submission only. Day 20 is the absolute internal deadline, with no extension or contingency buffer.
- Prioritize P0; implement P1 only when the mandatory workflow is reliable and time remains before the freeze. No P2 work during the challenge. Do not expose incomplete functionality or sacrifice security, correctness or usability. Report schedule risks immediately; propose a smaller working implementation or explicit scope reduction for approval if P0 becomes infeasible. Avoid speculative abstractions and unnecessary dependencies.
