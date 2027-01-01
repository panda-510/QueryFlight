# Contributing to QueryFlight

Start with the [installation](README.md#setup) and [demo](docs/DEMO.md). Before proposing code, check access and reuse rights with the owner. The feature freeze remains in force. Discuss defects in [Issues](https://github.com/panda-510/QueryFlight/issues) when you have access. For security concerns follow [private reporting](SECURITY.md).

Include a commit, OS and tool versions, integration mode, synthetic steps, expected and actual outcomes and a minimal sanitized example. For performance reports add dataset, worker count, warm-ups, deadlines, failures, resource limits and raw sanitized samples. Exclude credentials, real schemas, request payloads, local paths and private logs.

Read [AGENTS.md](AGENTS.md), [Git workflow](docs/GIT.md) and [testing](docs/TESTING.md). Start from develop, keep changes focused, add regression coverage and use Conventional Commits. Explain the impact, safety boundary and commands run in the PR. Use disposable targets only. Preserve independent evidence and seek required review before merging.

## Support matrix

| Surface | Verified path | Boundary |
|---|---|---|
| Installation | [macOS ARM64 Docker and Compose](evidence/acceptance/a.md), Linux CI jobs | No Windows, native Linux desktop or remote host certification |
| Browser | [Chromium desktop and mobile viewport](evidence/acceptance/f.md) | Emulation excludes actual mobile device acceptance |
| Database | PostgreSQL restricted reader and [synthetic sandbox](evidence/acceptance/b.md) | Only eligible structures and SELECTs. SQLite is metadata only |
| API | [HTTP workload and imports](evidence/acceptance/d.md) | Authorized test instances. No OAuth flow or script execution |
| Tracing | [In-process FastAPI and SQLAlchemy 2](evidence/acceptance/c.md) | Bounded memory, no distributed collector |
| Automation | [CLI and Actions](docs/CI_INTEGRATION.md) | Trusted policy, data and repository settings required |
