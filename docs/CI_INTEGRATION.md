# Gate a pull request with QueryFlight

The [working workflow](../.github/workflows/performance.yml) uses an ephemeral Linux runner with read-only repository access. It starts the independent HTTP application and QueryFlight, waits for health, exercises real positive and negative controls, evaluates a required gate and publishes Markdown and sanitized JSON. An always-run step removes only its disposable Compose project. The exercise expects exit 5 for deliberately broken versions. The independent healthy check propagates the CLI status directly.

## Reproduce locally

Use a fresh checkout with Docker Compose, uv, free local ports and the private local values from [Setup](../README.md#setup). Run these commands from the repository root with unused output names.

```sh
export COMPOSE_PROJECT_NAME=qf-gate-demo
export QF_API_TARGETS=http://api-fixture:9090=fixture
(cd backend && uv sync --frozen --python 3.12)
docker compose --profile api-demo up --build --wait --wait-timeout 180 app api-fixture
policy=examples/performance
./queryflight --json benchmark "$policy/workload.json" --out reference-run.json
./queryflight baseline create reference-run.json --workload fixture-get-v1 \
  --dataset empty-v1 --environment compose-test --revision reference --out candidate.json
./queryflight baseline validate candidate.json
./queryflight budget validate "$policy/budget.json"
./queryflight --json benchmark "$policy/workload.json" --out current.json
./queryflight compare candidate.json current.json "$policy/budget.json" \
  --workload fixture-get-v1 --dataset empty-v1 --environment compose-test --revision working
./queryflight --json gate "$policy/baseline.json" current.json "$policy/budget.json" \
  --workload fixture-get-v1 --dataset empty-v1 --environment compose-test --revision working \
  --out report.json --summary summary.md
```

Run the optional positive and negative controls only on a disposable demo project. This recreates the fixture with its failing behavior and restores it for the corrected run. Always clean up this project after testing, including after failures. The volume flag deletes its data.

```sh
backend/.venv/bin/python scripts/check_regression.py examples/performance reports
docker compose --profile api-demo down --volumes
```

File commands work offline after installation. A portable current snapshot already includes context, so omit the four labels for that input. See [budget semantics](PERFORMANCE_BUDGETS.md). Output files must be new. Only `baseline create --replace` can explicitly replace an existing validated baseline. Use it after approval only. Keep baseline updates out of the gate job.

| Exit | Meaning |
|---|---|
| 0 | Valid command or passed gate. Benchmark completion alone can include HTTP errors. |
| 2 | Invalid input, service rejection, unsafe destination or file error |
| 3 | Service unavailable |
| 4 | Benchmark execution failed or deadline reached |
| 5 | Required performance budget failed |
| 6 | Incompatible or required evidence inconclusive |
| 130 | Cancellation or interruption |

## Use your own application

Adapt the linked workflow in the application repository. Keep runner permissions, isolated startup, summary, artifact and cleanup steps. Use a fresh GitHub-hosted runner. Never run untrusted changes on a privileged or persistent host.

1. Check out the application into `candidate` without persisted credentials. Separately check out QueryFlight into `lab` using actions/checkout with repository `panda-510/QueryFlight` and a reviewed immutable commit containing the CLI. Set the run working directory to `lab`. Check out your application policy into `reference` at the PR base SHA. Remove the QueryFlight-specific bootstrap condition. Require missing policy to fail.
2. Build your disposable test image from the candidate. Run it with synthetic data only, on a private network reachable from QueryFlight. For a Dockerfile listening on 9090 with its own health check, the following replaces the fixture startup after configuring the same ephemeral .env and installing the CLI. Use an unused network range, and replace the example service and port consistently if needed.

```sh
docker build -t candidate-test ../candidate
docker network create --internal --subnet 172.30.41.0/24 qf-test
docker run -d --name subject --network qf-test --ip 172.30.41.10 \
  --cap-drop ALL --security-opt no-new-privileges --memory 256m --cpus 1 candidate-test
export QF_API_TARGETS=http://subject:9090=172.30.41.10
docker compose up --build --wait --wait-timeout 180 app
docker network connect qf-test "$(docker compose ps -q app)"
timeout 60 sh -c 'until [ "$(docker inspect -f "{{.State.Health.Status}}" subject)" = healthy ]; do sleep 1; done'
```

3. Change the [workload](../examples/performance/workload.json) URL to your authorized test route and give it a public stable ID. Use the [CLI configuration guide](CLI.md) for parameters, headers, bodies and QF_INPUT_ references. Use synthetic credentials on PRs. Never send production secrets to candidate code. Avoid query credentials and use trusted HTTPS for real private inputs. Keep target registration operator-controlled.
4. Run the reference procedure on an approved application revision in the same environment. Review the labels, resource limits and expected statuses. Store baseline, workload and calibrated policy under `examples/performance` on the protected base branch. Use a separate reviewed change for an intentional refresh.
5. Replace the demonstration harness and enforcement steps with the following run block. Set the three public identity labels to match your reviewed reference. Use the configured endpoint's private inputs only at runtime. Preserve the actual exit code.

```sh
mkdir reports
policy=../reference/examples/performance
./queryflight --json benchmark "$policy/workload.json" --out reports/current.json
./queryflight gate "$policy/baseline.json" reports/current.json "$policy/budget.json" \
  --workload orders-read-v1 --dataset seeded-v1 --environment linux-test \
  --revision "$GITHUB_SHA" --out reports/gate.json --summary reports/gate.md
```

6. Change the upload path to `lab/reports/*.json`. Keep the job summary even on failure. In the always-run cleanup step remove the disposable Compose project, remove the dedicated subject container with `docker rm -f subject` and remove its network with `docker network rm qf-test`. This adaptation assumes a service with a Docker health check. Only the repository fixture workflow was exercised here.

## Trust and enforcement

The first gate in PR #14 pins policy commit `6d19fcf61f4bc1dce2cb5ad51f223ccfb6cdb7e4` for Day 12 base `8b3747d`, which contains no policy. Subsequent PRs use the exact base SHA. This prevents a PR's ordinary baseline edits from changing its reference. Repository owners still need to protect workflows, harnesses, labels and policy updates. This demonstration runs the candidate evaluator and harness in the same writable runner workspace as the policy checkout. Candidate code can alter the evaluator, workflow, evidence or checked-out policy. Separate checkout alone provides no tamper resistance. For adversarial PRs enforce an organization-managed required workflow or a separately controlled, pinned evaluator and review changes with trusted code owners. Do not rely on a job name alone. Treat uploaded artifacts as untrusted, never execute them, and never use pull_request_target to run candidate code with privileges.

After the job has run, an administrator can create or edit a branch ruleset for the target branch in Settings → Rules → Rulesets. Require status checks before merging, select **Performance gate** from GitHub Actions and retain existing checks and review requirements. Require reviewed policy changes and prevent bypass. No branch settings are changed by QueryFlight. The workflow triggers on PRs to develop and main. Add your branch or merge-queue trigger if required.

## Observed local controls

The fixture used 100 measured GETs, five workers, two warm-ups and expected status 200 per run. Healthy produced 100 successes at 107.05 req/s and p95 52.50 ms. Regressed produced 100 HTTP 503 failures at 108.96 req/s and p95 50.76 ms. Corrected produced 100 successes at 111.96 req/s and p95 46.95 ms. No timeouts occurred. The slightly faster failures demonstrate why an error budget matters.

Equivalent five-order PostgreSQL responses used two queries, then six with four repeated executions and one potential N+1 finding, then two. Both series produced actual gate exits 0, 5 and 0. See the [six reports](../evidence/day-13/) and [desktop](../evidence/screenshots/day-13-desktop.png) and [mobile](../evidence/screenshots/day-13-mobile.png) captures. These are controlled observations with no production capacity claim.
