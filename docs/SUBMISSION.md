# Build with Codex · submission preparation

**Private review draft.** The future versioned GitHub release will supply a local Docker workflow. No public hosted service, published release or completed submission exists in this record.

| Required field | Prepared content | Owner check |
|---|---|---|
| Project Title | QueryFlight — Local-first API & SQL Performance Lab | Confirm spelling and final title. |
| GitHub Repository Link | [panda-510/QueryFlight](https://github.com/panda-510/QueryFlight) | Approve public access and ensure the default branch displays the approved README. |
| Codex Evidence Pack Link | [Evidence landing page on the reviewed documentation snapshot](https://github.com/panda-510/QueryFlight/tree/9a3905e156255a705ebb0342e445855ecc8a2cd6/evidence) | Review only. Prefer the Engineering Flight Recorder after anonymous verification. Otherwise use the [repository landing page](../evidence/README.md) on a verified public revision with working MP4 links. Validate in a signed-out browser. |
| Live Project URL or Runnable Release Link | Pending authorized versioned GitHub release | Copy the actual published release permalink only after testing its archive. Do not submit a draft PR, localhost or an invented URL. |

## Runnable release handoff

Day 20 preparation is authorized. Publication requires separate approval. The candidate uses 1.0.0 in the manifests, CLI, API and UI. Follow the [Git workflow](GIT.md) and wait for explicit approval before creating v1.0.0. Attach a source archive containing the Compose and Docker files, CLI wrapper with executable permissions, both lockfiles, .env.example, test fixtures, documentation, evidence and approved notices. Exclude local environments, generated secrets, caches, personal material, database volumes and developer logs.

Record the exact commit, version, archive SHA-256, platform, prerequisites and known limits. Verify a fresh extraction with [Setup](../README.md#setup) beginning at private configuration, readiness and seed counts, CLI status, [demo](DEMO.md), expected regression exits and safe shutdown. Verify actual release downloads, license terms and evidence navigation without repository membership. Update [Ship](../evidence/README.md#eight-stages-of-engineering) with the real release evidence. Do not claim cold offline installation.

## Owner decisions

The owner approved [Apache 2.0 and attribution](THIRD_PARTY.md) and confirmed redistribution rights. Before publication, check confidentiality, choose a private security reporting channel and authorize visibility and release actions separately. Review [manual interaction captures](../evidence/INTERACTIONS.md#manual-interaction-capture-list), [PDF](../evidence/flight-recorder/QueryFlight.pdf), [demo](DEMO.md) and [announcement](LAUNCH.md). No post or submission is authorized here.
