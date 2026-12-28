# Owner acceptance walk-through

Use only a new disposable project on a trusted host. Keep your current installation running. Do not paste credentials into reports or use a real write target.

1. **Start a separate installation.** Follow [the disposable fixture setup](../../docs/TESTING.md#disposable-commerce-acceptance) in a fresh checkout of `8940c85`. Use the CI configuration generator under umask 077, instead of the basic demo-only configuration. Do not seed a commerce store or run the test suite for this walk-through. Choose unused ports. For example, from that checkout run the following with the generated private file in place.

   ```sh
   export COMPOSE_PROJECT_NAME=qfownercheck APP_PORT=8088 POSTGRES_PORT=5588
   export QF_SERVICE=http://127.0.0.1:8088
   docker compose --profile database-demo --profile api-demo up --build --wait --wait-timeout 180
   (cd backend && uv sync --frozen)
   ./queryflight --json status
   ```

2. **Check Overview.** Open http://127.0.0.1:8088 in a fresh browser profile. Expect both stores ready, external access initially disconnected and counts of 12 products, 8 customers, 16 orders and 32 order items. Choose **Run demo request** for five orders. Switch themes, refresh, then switch back.
3. **Trace and analyze.** Choose **Explore demo → Compare lazy and eager loading**. Expect equivalent results for five orders, six SQL calls versus two and one in the control. Inspect query 2 and open it in SQL Analyzer. Expect sanitized text. Analyze `SELECT * FROM orders` for a wildcard finding. Analyze `SELECT FROM` for a parse error.
4. **Compare real traces.** In Baselines select the eager trace. Try creating a baseline without labels, then enter `orders`, `shop-v1`, `local` and `eager` for workload, dataset, environment and revision. Create the baseline. Select the lazy trace, change only revision to `lazy`, choose **Use current**, enable **SQL queries**, set maximum to 2, preview compatibility and evaluate. Expect failure at 6 queries. An equivalent new eager trace should pass. Export the report.
5. **Inspect the fixture.** Database → **Test connection → Connect** on the configured profile. Expect read-only status. Inspect `app.sandbox_subjects`. In Performance Lab select the external source, schema `app` and only that table. Preview, create and verify it is empty. Set 1,000 rows and seed 73. Preview generation, generate and look for a verified dataset.
6. **Run a measured trial.** In Experiments use `SELECT id, label FROM sandbox_subjects WHERE region_id = 42`, review candidates and select the key `region_id`. Run and require rollback confirmation. In Scale Lab use the same query and table, 1,000 and 10,000 rows, and the same optional key. Preview and confirm replacement of this disposable dataset only. Check matched results, the chart and JSON export. Timings and the improvement verdict can vary. Delete only the sandbox just created, verify deleted status and disconnect the fixture.
7. **Exercise API-only mode.** In API Collections import [OpenAPI YAML](../../examples/integration/openapi.yaml) and [Postman JSON](../../examples/integration/postman.json) individually. Expect a GET and POST. Use the registered disposable base URL `http://api-fixture:9090`, not the example file’s placeholder server. In API Benchmark set GET, `http://api-fixture:9090/ok`, 10 requests, concurrency 1, no warm-ups and expected status 200. Validate, start and export ten successes. Repeat with `/limited` and expect 429s with zero goodput. No write is required.
8. **Replay the recorded CI control.** Run the two commands below separately. Expect exit 0 then exit 5. These files are recorded examples, independent of the new browser results.

   ```sh
   ./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/pass.json
   ./queryflight gate evidence/day-15/baseline.json evidence/day-15/current.json examples/day-15/fail.json
   ```

9. **Stop safely.** In that same shell verify the project name, then run `docker compose --profile database-demo --profile api-demo down`. Named volumes remain. Close the disposable browser profile. Record any mismatch without private values. Stop on any identity mismatch or failed cleanup.

This guide is a set of acceptance instructions. No human tester results are implied.
