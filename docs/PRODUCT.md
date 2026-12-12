# Product scope
QueryFlight — Test your backend at tomorrow’s scale, today.
Audience: backend developers using FastAPI + SQLAlchemy + PostgreSQL.
Core flow: trace request → detect repeated SQL → simulate growth → benchmark → recommend index → verify → compare baseline.
P0: instrumented demo app; reusable tracing adapter; request detail with query timings; N+1 heuristic; deterministic synthetic data at 1k/10k/100k rows; bounded benchmark with p50/p95 and error count; one safe index experiment; saved baseline comparison; Docker Compose; public demo or runnable release.
P1 only after P0: 1M rows locally, CLI, CI regression gate, HypoPG. No arbitrary repo execution, cloud DB connections, AI runtime, auth system or multi-language support.
Acceptance: a fresh clone runs documented commands; all three demo scenarios use real measurements; UI explains limitations and no feature is represented as working without evidence.

Day 2 scope amendment (2026-12-12): the owner prioritized static PostgreSQL query analysis with SQLGlot, deterministic rule evidence and an analyzer UI. This is a separate parser-only input surface, never an arbitrary SQL execution surface. The original runtime flow above remains the longer-term product direction, not implemented functionality.
