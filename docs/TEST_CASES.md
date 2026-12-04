# Test Cases — TraceForge AI

## 1. Automated Backend Pipeline Tests (`backend/tests/test_backend_pipeline.py`)
| ID | Test Name | Category | Expected Result |
| :--- | :--- | :--- | :--- |
| TC-01 | `test_zip_slip_protection` | Security | Rejects `../../outside_evil.py` in ZIP archive with `RepoLoadError` ("Zip-Slip"). |
| TC-02 | `test_github_url_validation` | Security | Rejects `file:///etc/passwd` and non-GitHub URLs with `RepoLoadError`. |
| TC-03 | `test_sanitized_env_strips_secrets` | Security | Verifies `GEMINI_API_KEY` and `AWS_SECRET_ACCESS_KEY` are absent from sandbox env. |
| TC-04 | `test_ast_mapper_and_baseline_sandbox` | Functional | Indexes `demo-target-repo` AST symbols/call edges; baseline pytest reports 9 passed, 3 failed. |
| TC-05 | `test_patch_engine_blocks_existing_test_modification` | Integrity | Blocks any patch targeting `tests/test_suite.py` with `PatchApplicationError`. |
| TC-06 | `test_full_pipeline_with_self_healing_retry` | Integration | Simulates failed attempt 0, triggers self-healing retry 1, verifies `status == "VERIFIED"`, `repro_test_verified == True`, `after_tests.passed == 13`, `failed == 0`. |

## 2. Demo Target Repository Tests (`demo-target-repo/tests/test_suite.py`)
- **Total Tests:** 12 (9 passing initially, 3 failing initially)
- **Failing Initially:**
  1. `test_average_item_price_empty_cart`: Raises `ZeroDivisionError` in `ShoppingCart.average_item_price()`.
  2. `test_apply_coupon_save20`: Returns `40.0` instead of `160.0` due to `total * 0.20` bug.
  3. `test_token_invalid_at_exact_expiry`: Returns `True` instead of `False` at `current_time == issued_at + ttl_seconds` due to `<=` off-by-one bug.
- **After Repair:** All 12 original tests + generated `test_traceforge_repro_*` pass (`13/13` passed, `0` failed).
