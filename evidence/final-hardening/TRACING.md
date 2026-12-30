# In-process integration checks

Develop 8940c85. Original severity unavailable. Synthetic local Python probes and focused regression checks only. See [adapter setup](../../docs/RUNTIME.md).

| Finding | Observation and decision | Regression in [test_instrumentation.py](../../backend/tests/test_instrumentation.py) |
|---|---|---|
| A1 namespace, medium | A loaded host app blocked app.instrumentation. Relative core imports in instrumentation and runtime_analysis permit checkout-root backend.app imports. | test_host_app_package_is_independent |
| A2 import launch, medium | The same OpenAPI sample piped to the isolated module exited 1 from repository root and 0 from backend. onboarding.py now sets worker cwd explicitly without inheriting the environment. | test_document_worker_uses_own_package |
| A3 quoted SQL, medium | Two different quoted table names produced identical fingerprints after sanitization. instrumentation/sql.py separates local groups using a private process key. Names remain redacted and changing values keeps the same group. | test_quoted_shape_separation_and_omission |
| A4 caller, low | Simulated frames through a symlink yielded no attribution. A virtual environment frame was selected. instrumentation/runtime.py resolves paths and skips common dependency directories. | test_canonical_source_frame_selection |
| A5 bounds and process isolation | A 4,097-character SELECT and SHOW search_path both omitted SQL and digest as designed. Timing and outcome remain event fields. No remote ingestion or cross-worker aggregation is promised. | test_normalization_cache_is_bounded_and_oversize_omitted and A3 |

The A1, A3 and A4 regressions failed on the original implementation. The initial A2 regression also omitted required document info, corrected in the test. Its independent pre-fix reproduction used the repository OpenAPI JSON example. From backend, the locked local environment ran `python -m pytest -q tests/test_{instrumentation,runtime_analysis,explorer}.py` with 88 passed and one TestClient deprecation warning. Ruff checks on trace code and tests passed. The documented standalone import command passed. These checks do not establish live PostgreSQL application acceptance.
