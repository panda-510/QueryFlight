# Import compatibility checks

The task brief did not specify original severities. These are local assessments of synthetic document parsing against 8940c85. No external service was called for these checks.

| ID | Assessment and reproduction | Decision and coverage |
|---|---|---|
| C1 | Medium. Postman reread the unfiltered header list for Content-Type. A disabled multipart entry overrode active JSON. Raw body guessing also converted explicit JSON into plain text. | Filter once, reject duplicate active names, respect explicit media and reject incompatible formats. test_active_header_wins, test_explicit_media_precedence |
| C2 | Medium. Import accepted reserved headers including Cookie despite later benchmark rejection. Disabled Authorization already worked. | Share the runtime header predicate. test_reserved_import_headers |
| C3 | Low. OpenAPI 3.1 simple documents worked but annotated local references were refused by an unconditional single-key check. | Allow bounded summary and description annotations only. test_openapi_ref_annotations_only |
| C4 | Low. Mixed-case media names failed exact comparisons. Operator pins and origins retained surrounding spaces. | Normalize media, strip operator field boundaries and refuse duplicate origins. test_media_and_unsupported_modes, test_operator_config |
| C5 | Intentional restrictions. OAuth2 and multipart previews returned unsupported. The 256 KiB limit protects the disposable parser. HTTP transports disable environment trust and do not accept custom CA uploads. | Keep limits and verified TLS. See [operator guidance](../../docs/API_IMPORT.md#when-an-operation-is-disabled). No live custom-CA or OAuth exchange performed here. |

Changed [parser](../../backend/app/import_document.py) and [target validation](../../backend/app/http_target.py). Eight new cases failed before remediation. During verification the manual endpoint fixture also needed its required public ID and name. The corrected [tests](../../backend/tests/test_import_contract.py) and selected existing parser checks passed with 30 passed, 25 deselected and a Starlette test client deprecation warning. Ruff passed on both modules and the new test file.

Run in backend with the locked environment.

```sh
.venv/bin/python -m pytest -q tests/test_import_contract.py tests/test_onboarding.py -k 'import_contract or test_local_reference or test_postman or test_yaml_and_body or test_limits or test_reject_document'
```
