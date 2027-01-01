# QueryFlight CLI

Run from the repository root on a trusted development machine. Install uv and synchronize the locked Python environment. Start the [local service and independent demo](API_BENCHMARKING.md) first. The executable wrapper uses backend/.venv and calls the same service as the browser.

```sh
(cd backend && uv sync --frozen)
./queryflight --help
./queryflight --version
./queryflight status
printf '%s\n' 'SELECT id FROM orders WHERE id = 7' | ./queryflight --json analyze
./queryflight benchmark --url http://api-fixture:9090/ok --requests 100 --concurrency 1
./queryflight --json benchmark --url http://api-fixture:9090/ok --requests 1000 --concurrency 10 --rate 25 --seconds 120 --confirm --out run.json
```

Use --service before the command or set QF_SERVICE to the loopback service origin. The default is http://127.0.0.1:8000. This URL addresses QueryFlight. The target URL must be reachable and registered from the backend. No remote control service, proxy environment or redirects. Static SQL analysis reads stdin and uses the existing analyzer. Treat analysis output as private.

For a simple GET or a workload file, --rate caps starts per second and --seconds sets the overall deadline. Omit the rate for an explicitly approved unpaced trial. The default deadline remains 60 seconds. Use --preview to inspect the validated plan without starting traffic. A million-request plan including warm-ups is the ceiling. Always confirm the service owner’s capacity first. See [presets and lifecycle](API_BENCHMARKING.md#choosing-a-workload). The console distinguishes all completions per second from successful responses per second. JSON retains the existing rps field and adds goodput.

## Manual configuration

Save the following as a local workload file named item.json. Set QF_INPUT_FIXTURE privately to the fixture-only value described by backend/tests/http_fixture.py. For Bash, `read -rs QF_INPUT_FIXTURE` followed by `export QF_INPUT_FIXTURE` avoids including the value in shell history.

```json
{
  "endpoint": {
    "version": "qf-endpoint-1",
    "id": "item-create",
    "name": "Test item",
    "method": "POST",
    "url": "http://api-fixture:9090/items/{id}",
    "path": {"id": "7"},
    "query": {"page": "2", "ms": "35"},
    "headers": {"X-Case": "ok"},
    "auth": {"kind": "bearer", "value": {"env": "QF_INPUT_FIXTURE"}},
    "body": "{\"item\":7}",
    "content_type": "application/json",
    "timeout": 5,
    "expected": [201]
  },
  "environment": "test",
  "requests": 30,
  "warmup": 2,
  "concurrency": 2,
  "rate": 12,
  "seconds": 60
}
```

```sh
./queryflight benchmark item.json --preview
./queryflight --json benchmark item.json --confirm --detach
./queryflight --json results "$JOB_ID" --out snapshot.json
./queryflight cancel "$JOB_ID"
./queryflight --json results "$SIMULATION_ID" --simulation
```

Use the returned id for JOB_ID or a Scale Lab ID for SIMULATION_ID. Results are process-local. Output files must be new. Keep private inputs outside version control. No production credentials or URL query strings on the command line.

- Review possible effects, then pass --confirm for POST, PUT, PATCH, DELETE or any method totaling at least 1,000 requests with warm-ups. --preview performs registration and DNS checks without sending the workload. --detach returns immediately. Otherwise progress goes to stderr in human mode. Ctrl+C requests cancellation when the run ID is available. Confirm final state via results.
- Auth kinds are none, bearer, basic, header and query. Basic also requires username. For API keys, set key to the header or query name. The CLI resolves objects with the single field env naming a QF_INPUT_ variable inside auth, headers, path, query or body only. Never use untrusted files or unreviewed environment references.
- For several definitions use an endpoints array in place of endpoint and select exactly one via --endpoint-id. --base-url changes the origin of a plain definition without auth, headers, query, body or path inputs. Configure private inputs separately for each target. --requests and --concurrency override file values. Day 14 importers will use this contract.
- Exit 0 indicates a successful command, including a completed benchmark that observed HTTP errors. Exit 2 means invalid configuration, authorization, busy service or file errors. Exit 3 means an unavailable service. Exit 4 means execution failed, including its overall deadline. Exit 130 indicates cancellation or interruption. No regression thresholds are applied.

## Verify locally

Use a dedicated api-demo project with COMPOSE_PROJECT_NAME and QF_SERVICE pointing to that same deployment. No other benchmark clients should run during the checkpoint.

```sh
backend/.venv/bin/python scripts/check_cli.py
QF_CHECKPOINT=local-http-checkpoint.json backend/.venv/bin/python scripts/check_cli.py
```

The first command drives actual CLI subprocesses, including interruption. The second runs the 100 and 1,000 request checkpoints and queries the fixture's independent counters with Compose exec. Use a fresh output path. Docker access is needed only by the verification script on the operator machine.

## Day 13 performance gates

Use [baseline create, validation, compare and gate](CI_INTEGRATION.md) offline with reviewed files. Exit 5 means required failure and 6 means incompatible or insufficient evidence.

### Single requests and write methods

The URL shortcut uses GET. For GET, POST, PUT, PATCH, DELETE, HEAD or OPTIONS set `endpoint.method` in a workload JSON file. Set `warmup` to zero and run `./queryflight benchmark workload.json --requests 1 --concurrency 1`. Add `--confirm` only after checking the target and write effects. Preview alone sends no endpoint request. The CLI uses the [same request fields and body sequence](API_BENCHMARKING.md#validate-one-request). For secrets use runtime references such as `"value":{"env":"QF_INPUT_CREDENTIAL"}` inside `endpoint.auth`. Keep secret values out of files, shell arguments and public identifiers.

### Sequence syntax in workload files

The body must already be valid for the chosen content type before substitution. For JSON, enter `{"item":"fixture-{{qf:sequence}}"}` as the body. Escape the inner quotes in the workload file.

```json
{
  "content_type": "application/json",
  "body": "{\"item\":\"fixture-{{qf:sequence}}\"}"
}
```

For a URL-encoded form, set `content_type` to `application/x-www-form-urlencoded` and `body` to `item={{qf:sequence}}`. The unquoted JSON value in `{"item":{{qf:sequence}}}` is invalid and fails preview with exit code 2. Use `--preview` to validate before confirming a write.
