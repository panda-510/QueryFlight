# Five QueryFlight engineering investigations

These are retrospective summaries of repository history and recorded runs. They contain no reconstructed conversation or purported verbatim prompts. The linked evidence comes from the original milestones. The [engineering log](../LOG.md) records the work and failed attempts. Links to PRs identify the review history without implying external acceptance.

## 1. Why a million attempts produced fewer server receipts

The owner required a real million-call workload with bounded memory, independent counts, cancellation and no hidden retries. The original engine kept every duration and repeatedly sorted the samples. Codex retained exact small runs, introduced bounded histograms for workloads above 10,000 calls and limited history to 120 one-second intervals per phase.

The [first ten-worker run](../day-17/http-1000000.json) timed out 95 times. Four workers and a longer timeout still missed two receipts. A single worker reached one million, which left concurrent behavior unresolved. Codex used HTTPX event and cancellation traces on two 100,000-attempt trials. The second showed lock acquisition before dispatch for all 19 timeouts. Each worker then received a reusable single-connection transport sharing a verifying TLS context.

With the original ten workers and five-second timeout, the receiver counted 1,000,000 HTTP 200s in 269.048 measured seconds. Client peak RSS was 80.02 MiB and all ten connections closed. This two-byte loopback result cannot establish production capacity or explain each earlier timeout individually.

[PR #18](https://github.com/panda-510/QueryFlight/pull/18) · 3bf404f, db046f0, 5239f63 · [Diagnostics, correction and raw results](../day-17/HTTP.md)

## 2. Multiple IPv4 answers without destination switching

Manual testing exposed a rejection for a host with two A records. The owner permitted an HTTP-only compatibility fix while preserving SSRF controls, hostname verification and one confirmed destination. Codex traced both single-address checks and reproduced HTTP 409 with controlled DNS and two Compose replicas. Both counters stayed at zero.

The correction validates every address, compares unordered sets during authorization and use, and connects only to the approved pin. A changed set requires review. The original hostname remains available for TLS. PostgreSQL retains its single-address policy. Tests exercised mixed prohibited answers, changed sets, wrong hostnames and untrusted certificates.

Two runs of ten calls plus two warm-ups increased the selected replica counter from 133 to 145 to 157. The other stayed at zero. No public CDN was benchmarked. A single confirmed IP may still front several servers.

[PR #17](https://github.com/panda-510/QueryFlight/pull/17) · 31b917b · [DNS investigation](../LOG.md#day-16--http-dns-compatibility-investigation-2026-12-25) · [Policy](../../docs/API_BENCHMARKING.md)

## 3. Remembering an approval without replaying credentials

The owner wanted developers to resume after navigation and restart without silently extending authorization. Codex separated inspected server grants in local SQLite from public settings and browser history. The browser cannot grant network authority. DNS and policy are rechecked. Runtime secrets and manual bodies are transient.

A first browser pass missed a lost write on immediate reload. Waiting for IndexedDB transaction completion fixed that race. Direct navigation also exposed missing frontend routes, which were added to the server allowlist. Automated Chromium checks reopened the profile, restarted the app, verified a four-call run and baseline, and inspected decrypted local records for private markers. The packaged suite passed 61 with one duplicated mobile path skipped at that milestone.

Storage can be denied or cleared. Same-origin code can use the local key. A stored profile does not prove a live connection. Human onboarding speed remains unmeasured.

[PR #17](https://github.com/panda-510/QueryFlight/pull/17) · 6ecb14b, 5de9264 · [Restart and privacy evidence](../day-16/README.md)

## 4. Testing an index without modifying the source

The owner required schema-only extraction, synthetic rows, ownership checks and rollback on completion or interruption. During safety verification Codex found that partial creation and ledger transitions could make recovery unreliable. Ownership markers were separated from schema recreation, cleanup required verified identity and successful deletion retained the correct ledger state. Tests checked identity mismatch, unrelated sentinels and conflicting lifecycle operations.

Codex then exercised the candidate B-tree on a verified disposable dataset. PostgreSQL tests covered rollback after DDL errors, cancellation, deadline and storage refusal. Source record 42 and the original schema survived. In the [million-row trial](../day-10-index.json), median execution fell from 10.157 to 0.275 ms, but the sample spread exceeded the difference. The recorded verdict was **inconclusive**. Three samples per side, fixed ordering, cache effects and unmeasured write costs limit inference.

[PR #9](https://github.com/panda-510/QueryFlight/pull/9) · 9a7d0b0, 4d8834b · [PR #11](https://github.com/panda-510/QueryFlight/pull/11) · c3a31e8, 0109487 · [Safety and experiment log](../LOG.md)

## 5. Integrating a separate application

The owner required independent acceptance beyond the built-in shop. Codex used the pinned FastAPI template backend, its actual API and an isolated PostgreSQL instance. It kept upstream routes, authentication, SQL and migrations unchanged. A port collision, restrictive checkout permissions and an unsupported environment value interrupted initial setup. A free port, readable checkout and private configuration enabled startup. Schema preview then exposed an unsupported unconstrained varchar case, corrected in 77d66a9.

The run discovered 23 operations, supported six, verified a restricted TLS connection and measured authenticated calls. It generated 51,000 synthetic rows, tested an index and verified matching source schema, row digests, counts and index definitions. Separate in-process instrumentation observed three cursor calls. Browser and CLI regression results agreed on pass and failure. The Day 15 write test stopped at preview. [Later CRUD evidence](../day-17/HTTP.md) came from a separate disposable receiver.

Coverage is limited to the documented import subset and tested environment. The [onboarding times](../day-15/onboarding.json) are automated elapsed times with cached tooling.

[PR #16](https://github.com/panda-510/QueryFlight/pull/16) · 77d66a9, 261f7a2 · [Acceptance matrix](../day-15/README.md) · [Source preservation](../day-15/source.json)
