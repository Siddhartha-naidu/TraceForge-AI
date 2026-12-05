# Test Cases — TraceForge AI

## 1. Automated Backend Pipeline Tests (`backend/tests/test_backend_pipeline.py`)
| ID | Test Name | Category | Expected Result |
| :--- | :--- | :--- | :--- |
| TC-01 | `test_zip_slip_protection` | Security | Rejects `../../outside_evil.py` in ZIP archive with `RepoLoadError` ("Zip-Slip"). |
| TC-02 | `test_github_url_validation` | Security | Rejects `file:///etc/passwd` and non-GitHub URLs with `RepoLoadError`. |
| TC-03 | `test_sanitized_env_strips_secrets` | Security | Verifies `GEMINI_API_KEY` and `AWS_SECRET_ACCESS_KEY` are absent from sandbox env. |
| TC-04 | `test_ast_mapper_and_baseline_sandbox` | Functional | Indexes `cart.py`, `auth.py`, `loop_processor.py`; baseline pytest reports 11 passed, 4 failed (15 total). |
| TC-05 | `test_patch_engine_blocks_existing_test_modification` | Integrity | Blocks any edit targeting `tests/test_suite.py` with `PatchApplicationError`. |
| TC-06 | `test_guided_investigation_and_user_fix_verification` | Integration | Runs Socratic investigation (`GUIDED_READY`), then applies simulated user edits across all 3 files and verifies `verified == True`, `after_tests.passed == 16`, `failed == 0`, `len(diffs) == 3`. |
| TC-07 | `test_gemini_503_backoff_and_failover` | Resilience | Verifies `1.0s` + `2.0s` exponential backoff on `503 UNAVAILABLE` and automatic failover to the next model. |

## 2. Demo Target Repository Tests (`demo-target-repo/tests/test_suite.py`)
- **Total Tests:** 15 (11 passing initially, 4 failing initially)
- **Failing Initially:**
  1. `test_average_item_price_empty_cart`: `ZeroDivisionError` in `ShoppingCart.average_item_price()`.
  2. `test_apply_coupon_save20`: Returns `40.0` instead of `160.0` due to `total * 0.20` bug.
  3. `test_token_invalid_at_exact_expiry`: Returns `True` instead of `False` due to `<=` off-by-one boundary check.
  4. `test_collect_valid_events_with_negatives`: Fails with `TimeoutError` (1.5s guard) due to missing `idx += 1` before `continue` in `loop_processor.py`.
