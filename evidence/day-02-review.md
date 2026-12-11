# Day 2 local review — 2026-12-12

Method: a separate review pass by the same Codex assistant that implemented the change, using source inspection, targeted regression tests, actual API/Compose runs and visual inspection of Playwright screenshots. This is self-review, not an independent human review, separate-agent review or GitHub Codex review. Exact model identifier and effort setting were not exposed; neither is inferred. GitHub review availability will be recorded only after publication.

Scope: AGENTS.md adherence; correctness of parser/AST/fingerprints/rules; API request/response bounds; subprocess lifecycle; absence of SQL execution/storage/logging; frontend accessibility/stale-state behavior; maintainable module boundaries; tests, documentation and Day 1 regression behavior. No penetration test or formal security audit is claimed.

| Finding | Resolution and evidence |
|---|---|
| SQLGlot classifies AND/OR as functions, causing ordinary combined WHERE predicates to trigger QF006 | Exclude connectors and subquery predicates; positive/negative rules plus Boolean-filter regressions |
| Initial lexical CTE matching included nonrecursive self/forward references and ignored quoted identifier case | Respect preceding CTE visibility, nested scope and PostgreSQL identifier case; scope regression cases |
| Trailing comments after a semicolon appeared as another parser statement | Ignore SQLGlot comment-only Semicolon nodes; still reject multiple real statements; fingerprint equivalence regression |
| Parent filter lists included nested SELECT predicates | Restrict filter ownership to the current query block; complex query regression |
| EXISTS queries lacked subquery entries | Report EXISTS query bodies along with Subquery nodes; nested structure regression |
| Negative numeric constants retained their unary node in fingerprints | Replace negative numeric literal nodes with numeric placeholders; preserve general unary/operator structure; fingerprint regression |
| Screenshot review showed RANK() listed as an aggregate as well as a window | Exclude window-owned functions from aggregate list; query-block regression and refreshed screenshots |
| Editor label initially applied to its wrapper rather than editable content | Set CodeMirror content attributes; browser tests access editor by textbox role/name |
| Worker startup/pipe failures could escape sanitized error handling | Handle OSError/EOFError and use safe HTTP 503; timeout/capacity/cleanup and HTTP mapping tests |
| First browser evidence assertion matched four disclosure elements | Scope assertion to expanded finding; rerun both viewport journeys |
| Full-page screenshots captured sticky navigation at a scrolled position | Scroll to top before capture; regenerate and inspect evidence |
| Malformed Unicode test initially expected parser error rather than request error | Pydantic already rejects it before parsing; corrected contract assertion to invalid_request / 422 |

Architectural assessment: analysis modules have no SQLAlchemy/database dependency. A dedicated parser process contains CPU work under a deadline, and API/body/AST/finding limits bound normal use. UI renders SQL as text, makes no external runtime requests in tested journeys, and distinguishes structural observations from potential concerns. Integration checks submit a synthetic DELETE for parsing and verify the demo orders are unchanged. No runtime performance improvement is claimed.

Accepted limitations: permissive SQLGlot grammar, syntactic references rather than schema/lineage resolution, conservative false negatives, optional token anchors, version-bound fingerprints, per-process concurrency rather than global hosted quotas, no authentication/full memory sandbox, Chromium-only/light-theme verification, and a nonblocking editor bundle-size warning. See docs/SQL_ANALYSIS.md and docs/KNOWN_ISSUES.md. Merge remains subject to owner approval and latest-head CI.

Publication snapshot: [PR #2](https://github.com/panda-510/QueryFlight/pull/2), head `901f9b5`, all six configured checks successful. [Codex review requested](https://github.com/panda-510/QueryFlight/pull/2#issuecomment-7634596417), but no bot response, submitted review or inline review findings observed. The integration is unconfirmed, so the local self-review remains the only completed code review. No independent approval is inferred.
