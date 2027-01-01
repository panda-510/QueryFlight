# Drafts for owner review

Hold all copy until licensing, public access and approved release references are verified. No post, metadata change, release or submission is implied.

## LinkedIn

How many database calls does it take to return five orders?

In the QueryFlight demo, lazy loading takes six. Eager loading returns the same result in two. That difference is easy to miss in a code review and easy to catch with a query-count budget.

I built QueryFlight for the GeeksforGeeks Build with Codex challenge to help developers investigate performance locally. Trace FastAPI requests, inspect PostgreSQL through a restricted login, or benchmark an authorized test API. Try a temporary index against generated rows and check the result before proposing a migration.

One experiment changed the scan but saved just 0.031 ms on 1,000 synthetic rows. QueryFlight treated the difference as too small to call meaningful. That’s the kind of evidence I want before changing a schema.

Developers, QA teams and engineering leaders, try the Docker demo at https://github.com/panda-510/QueryFlight/tree/develop. What would you put in your first regression budget? I’d welcome feedback, sanitized issues and contributions through GitHub.

## Repository description

Local API and SQL performance lab for PostgreSQL experiments, FastAPI tracing, HTTP benchmarks and CI regression budgets.

Suggested topics · postgresql, fastapi, sqlalchemy, performance-testing, benchmarking, sql, github-actions, developer-tools

## Release announcement

QueryFlight brings request traces, synthetic PostgreSQL index experiments and HTTP regression gates into one local workflow. Start with the [Docker instructions](../README.md#setup), try the [guided demo](DEMO.md) and review [the measurements](MEASUREMENTS.md). Run on a trusted machine with isolated test targets. Tracing requires an in-process adapter. HTTP calls can have real side effects. See [supported configurations](../CONTRIBUTING.md#support-matrix) before connecting a service.
