# QueryFlight UI

Current browser coverage includes the [hardened packaged suite](../evidence/final-hardening/README.md). Earlier screen captures document their original builds.

## Day 16 workspace standard

This section supersedes the historical theme and navigation notes below. The shared shell has twelve routes grouped by workflow. Overview resumes or skips a three-path guide. Connections links live status to the existing editors. Settings includes local cleanup. Budgets remain part of Baselines. Dark is the initial palette. Use the header sun or moon button to change it. Both palettes set native color-scheme and the CodeMirror theme. Use semantic surfaces, foreground, input, link, focus, status and action tokens in frontend/src/index.css. Use the shared button, visible keyboard focus, native confirmation prompts and labeled controls. Avoid raw colors, nested main landmarks and page-specific shell padding. Use scrollable regions for wide data and the compact mobile navigation.

## State and privacy

| Lifetime | Data |
| --- | --- |
| Browser preferences | Theme, integration guide choice and visibility |
| Local settings | Numeric workload settings, built-in SQL example index, applied trace method and status, page offset without free text, latest benchmark UUID |
| Encrypted IndexedDB | Public templates and selected operation, profile details, request defaults, explicitly saved public SQL, recent measurements, comparison, budget and report |
| Document memory | Unsaved SQL, endpoint URL, manual overrides, free-text filters and schema selection scoped to the observed profile generation |
| Current form only | Credentials, request headers, parameter values and bodies. Re-enter private inputs after leaving the editor. |

On refresh, re-enter private values. See [workspace storage and recovery](SECURITY.md). Use **Check last benchmark** to retrieve a retained run. A stale UUID cannot authorize a request. Profile selection and connection state come from the server. Refresh after another tab changes the active profile. Storage denial must leave the app usable. Browser-native dialogs and chart title tooltips follow the operating system.

## Historical design notes

# UI design system
Professional developer console: light neutral canvas #F7F8FA, white surfaces, ink #172033, muted #64748B, accent #2563EB, semantic success #15803D, warning #A16207, error #B91C1C. Use accessible contrast, semantic CSS tokens and consistent 4/8px spacing. Typography: system sans with clear hierarchy, monospace for SQL and metrics. 8px radius, subtle borders, minimal shadows. No gradients, glass, excessive cards or decorative charts.
Use shadcn/ui or existing component system, Tailwind if already suitable, Lucide icons, Recharts for meaningful charts. Do not introduce competing component libraries.
Navigation: Overview, Traces, Scale Lab, Experiments, Baselines. Overview should guide first run. Trace detail shows request summary, query table, findings and evidence. Scale Lab shows dataset size, workload controls and progress. Experiments compare identical workloads with actual measurements. Baselines show compatibility and threshold results.
Every page: loading, empty, error, success states; keyboard access, visible focus, responsive layouts; status uses text and color. Use units, sample counts and readable SQL. No fake live indicators or placeholder actions. Test screenshots at 1440 and 390 widths using Playwright; inspect actual screenshots and fix overflow.

Day 2 adds SQL Analyzer after Overview, at `/analyzer`. Use the shared shell/tokens/Button and a local CodeMirror editor. Show query input, static-only disclosure, fingerprint, expandable structure and severity-grouped findings. Keep SQL evidence and recommendations accessible by keyboard. Editing clears stale results; byte limits disable submission. Empty, loading, successful/no-findings, parse-error and capacity-error states are verified separately. Light theme only, matching the existing application.

Future integration/onboarding requirements: guide users through one primary installation path and the supported database-only, API-only or full instrumentation mode, with advanced controls disclosed progressively. Explain prerequisites, authorization and actionable configuration errors. Label static, estimated and measured evidence distinctly; API-only results must not imply internal SQL attribution or runtime N+1 detection. Show supported frameworks and an honest demo path. The five-minute first-profile goal is unverified. These are documentation requirements only; no onboarding screens or mode selector are implemented by this update.

Day 4 replaces the Traces placeholder with Request Explorer. Reuse the shell, Button, EmptyState, tokens, Lucide and read-only CodeMirror. Provide a guided local demo, explicit retained statistics, normalized endpoint search/method/status filters, manual pagination/refresh and selected request details. Query bars compare observed cursor durations without invented execution offsets. Expand SQL inspection, copy only sanitized SQL, and distinguish Analyzer findings from runtime observations. Keep tables horizontally scrollable with readable columns on mobile and keyboard-accessible scroll regions. Existing light theme only; no other screen redesign.


Day 6 adds an explicit estimated-plan panel to SQL Analyzer. Static analysis remains parser-only and does not request a plan automatically. Identify the managed synthetic PostgreSQL database, accepted query subset, estimate-only meaning, planner cost units and missing measured details. Use a nested keyboard-accessible plan tree and link findings to supporting nodes. Examples must show actual PostgreSQL planner output; do not imply a named access strategy unless returned by PostgreSQL. Verify desktop/mobile overflow and inspect actual database-produced screenshots.

Day 7 adds Database Explorer as an independent database-only path. Show only the operator-configured profile name/database/version and explicit connection state; never request or display credentials. Require clear verify, connect and disconnect actions. Once connected, list only permitted schemas, use paginated table summaries and fetch columns/constraints/indexes only after selection. Label row statistics as estimates, disclose capped metadata, and state that no application records are read. Keep the Analyzer's static path available without a connection; offer schema-aware analysis and estimated plans only in the external context when connected/authorized. State that database-only use provides no HTTP attribution or runtime N+1 detection. Inspect real desktop/mobile screenshots, browser errors, wrap and overflow at 1440px and 390px widths.

Day 8 adds Performance Lab at `/lab`. Label source and sandbox sides explicitly. Offer only the managed demo and already configured/connected external source; schema/table choices must remain within the source allowlist. Display catalog row counts as estimates only. Show a bounded compatibility report before the explicit create action, with unsupported features and missing dependencies. After creation, show only verified schema metadata and the empty application-table result, never row browsing. Confirm deletion using the generated sandbox identity and state that the source is untouched. Use loading, empty, error, ready and deleting feedback; keep all lifecycle actions functional and keyboard-accessible. Synthetic data generation, index experiments and scale controls remain future milestones. Capture and inspect actual sandbox screenshots at 1440×1100 and 390×844 and verify there is no mobile horizontal overflow.

## Day 9 update

Show per-table counts, first-table presets, seed and distribution. Separate estimates from observations and label uncommitted progress. Confirm dataset identity before clear. See [generation details](SYNTHETIC_DATA.md).

## Day 17 benchmark feedback

A preset fills editable workload settings. Numeric changes return the selector to custom. Keep the workload preview separate from start confirmation. Display throughput beside goodput, failures, HTTP 429s and the observed success rate. Label large-plan approximations. Present recent intervals and lifetime counts separately. On return, query the server using the stored run ID and never submit a new start automatically. A status error must leave cancellation accessible for a previously observed live job. Keep authentication fields, body, URL and per-run confirmation out of saved settings.

## Day 18 contextual guidance

Overview and Connections share the same last-checked database status, browser approvals and one-item local trace list. A saved profile alone cannot establish readiness. The setup indicator reflects a connected profile, an unexpired browser approval or an observed local capture. It cannot establish instrumentation in another process. The guide remains optional. Recent measurements, the last comparison and index outcome come from existing local records. Refresh status rechecks services. It does not start workloads.

Guidance uses recorded counters and existing findings. A 5xx response is shown even if explicitly expected. Goodput uses the configured success rules. A spread notice requires at least 100 completions, a positive median and p95 at least twice the median. This relative display rule never changes the budget or benchmark. Dynamic SQL findings retain their evidence, confidence and limitations. Synthetic comparisons describe the median, observed plan and uncertainty separately from production impact.

Compare and Save carry the public run ID into Baselines. A missing selection requires a new choice. The budget link focuses the relevant section. CI and integration guides open GitHub in a separate tab on explicit selection and need network access. Local measurements do not depend on them.
