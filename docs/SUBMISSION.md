# Build with Codex · submission handoff

| Field | Verified destination |
|---|---|
| Project Title | QueryFlight — Local-first API & SQL Performance Lab |
| GitHub Repository Link | [panda-510/QueryFlight](https://github.com/panda-510/QueryFlight) |
| Codex Evidence Pack Link | [Engineering Flight Recorder](https://panda-510.github.io/QueryFlight/) |
| Live Project URL or Runnable Release Link | [QueryFlight v1.0.0](https://github.com/panda-510/QueryFlight/releases/tag/v1.0.0) |

The owner submits the form manually. The release runs locally with Docker Compose. GitHub Pages serves evidence only.

## Runnable release handoff

[PR #26](https://github.com/panda-510/QueryFlight/pull/26) passed seven checks. The [release revision](https://github.com/panda-510/QueryFlight/commit/2fb045d399c707d0fa00a8241d37d26bd3529b22) passed [three main jobs](https://github.com/panda-510/QueryFlight/actions/runs/53165936386). Two source builds matched byte for byte and all 480 files matched Git. Historical preparation labels inside that immutable snapshot refer to the period before publication.

Download [QueryFlight-v1.0.0.tar.gz](https://github.com/panda-510/QueryFlight/releases/download/v1.0.0/QueryFlight-v1.0.0.tar.gz) and [SHA256SUMS](https://github.com/panda-510/QueryFlight/releases/download/v1.0.0/SHA256SUMS). Check the archive before extraction.

```sh
shasum -a 256 QueryFlight-v1.0.0.tar.gz
```

Expected SHA-256 is `f11d73d33d5c040b4ca27716c8b254aedd7bed7af7b7de297b92052473264a7b`. Follow the [release instructions](https://github.com/panda-510/QueryFlight/releases/tag/v1.0.0) and [Setup](../README.md#setup). Start with fresh secrets and a unique Compose project on trusted loopback.

A fresh signed-out Chromium context retrieved all 14 assets. All 13 digests passed. The downloaded archive started three healthy services on macOS arm64 with available caches and alternate ports. The CLI reported 1.0.0. PostgreSQL and SQLite were ready after restart. Static analysis, the 12/8/16/32 seed summary, desktop and mobile Overview and the budget exits 0 and 5 passed. Disposable project resources were removed. Cold offline installation and independent human acceptance remain unverified.

See [the eight stages](../evidence/README.md#eight-stages-of-engineering), [license notices](THIRD_PARTY.md) and [limitations](KNOWN_ISSUES.md).
