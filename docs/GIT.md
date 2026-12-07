# Git workflow
Remote: https://github.com/panda-510/QueryFlight.git
Inspect remote/default branch and existing history before changes. main is stable release; develop is integration; feature branches start from current develop. If develop does not exist, create it from verified default branch with user approval for remote push. Use PRs into develop, release PR develop → main. Preserve meaningful commits; no forced history rewrites. Review diff and test output before merge; request @codex review if available. Solo project: do not imply another human reviewed it.
Examples: chore(repo): establish project instructions and CI; feat(tracing): correlate SQL events with HTTP requests; fix(tracing): reset request context after errors; test(benchmark): cover percentile and baseline rules; docs(release): document reproducible demo setup.
Never stage .env, tokens, raw session logs or private data. Check git diff --cached. Tag v0.1.0 only after release verification and approval.
