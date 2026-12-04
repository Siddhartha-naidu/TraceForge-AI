"""Unit and integration tests for TraceForge AI backend pipeline."""

import io
import os
import zipfile
from pathlib import Path
from typing import Type, TypeVar

import pytest
from pydantic import BaseModel

from app.config import Settings
from app.models.schemas import (
    AIInvestigationPlan,
    FilePatchEdit,
    RootCauseCandidate,
)
from app.services.ast_mapper import build_ast_index, format_numbered_sources
from app.services.llm_provider import BaseLLMProvider
from app.services.patch_engine import (
    PatchApplicationError,
    apply_file_edits,
    run_verified_repair_pipeline,
)
from app.services.repo_loader import (
    RepoLoadError,
    cleanup_workspace,
    create_isolated_workspace,
    extract_zip_safe,
    load_demo_repo,
    load_github_repo,
)
from app.services.sandbox_runner import build_sanitized_env, run_pytest_sandbox

T = TypeVar("T", bound=BaseModel)


class MockSelfHealingLLMProvider(BaseLLMProvider):
    """Mock provider that fails on attempt 0 and succeeds on attempt 1 to test self-healing."""

    def __init__(self) -> None:
        self.calls = 0

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str,
    ) -> T:
        self.calls += 1
        repro_code = (
            "from app.cart import ShoppingCart\n"
            "from app.auth import is_token_valid\n\n"
            "def test_repro_all_bugs():\n"
            "    cart = ShoppingCart()\n"
            "    assert cart.average_item_price() == 0.0\n"
            "    cart.add_item('Monitor', 200.0, 1)\n"
            "    assert cart.apply_coupon('SAVE20') == 160.0\n"
            "    assert is_token_valid(1000, 60, 1060) is False\n"
        )

        if self.calls == 1:
            # Attempt 0: incomplete fix (misses auth.py) to trigger self-healing retry
            plan = AIInvestigationPlan(
                summary="Initial partial fix for cart only.",
                root_causes=[
                    RootCauseCandidate(
                        file_path="app/cart.py",
                        function_name="ShoppingCart.average_item_price",
                        line_start=34,
                        line_end=38,
                        confidence=0.95,
                        explanation="Divides by total_quantity() without checking for zero.",
                    )
                ],
                reproduction_test_filename="tests/test_traceforge_repro_bugs.py",
                reproduction_test_code=repro_code,
                file_edits=[
                    FilePatchEdit(
                        file_path="app/cart.py",
                        original_snippet="        return round(self.subtotal() / self.total_quantity(), 2)",
                        replacement_snippet=(
                            "        qty = self.total_quantity()\n"
                            "        if qty == 0:\n"
                            "            return 0.0\n"
                            "        return round(self.subtotal() / qty, 2)"
                        ),
                        rationale="Guard against empty cart division by zero.",
                    )
                ],
                known_limitations=["Partial fix in attempt 0."],
            )
            return plan  # type: ignore[return-value]

        # Attempt 1: complete fix for all 3 bugs
        plan = AIInvestigationPlan(
            summary="Fixed empty cart ZeroDivisionError, SAVE20 discount math, and token expiry boundary.",
            root_causes=[
                RootCauseCandidate(
                    file_path="app/cart.py",
                    function_name="ShoppingCart.average_item_price",
                    line_start=34,
                    line_end=38,
                    confidence=0.98,
                    explanation="Divides by total_quantity() when cart is empty.",
                ),
                RootCauseCandidate(
                    file_path="app/cart.py",
                    function_name="ShoppingCart.apply_coupon",
                    line_start=50,
                    line_end=53,
                    confidence=0.96,
                    explanation="SAVE20 multiplies by 0.20 instead of 0.80.",
                ),
                RootCauseCandidate(
                    file_path="app/auth.py",
                    function_name="is_token_valid",
                    line_start=15,
                    line_end=18,
                    confidence=0.95,
                    explanation="Uses <= instead of < at exact expiration timestamp.",
                ),
            ],
            reproduction_test_filename="tests/test_traceforge_repro_bugs.py",
            reproduction_test_code=repro_code,
            file_edits=[
                FilePatchEdit(
                    file_path="app/cart.py",
                    original_snippet="        return round(self.subtotal() / self.total_quantity(), 2)",
                    replacement_snippet=(
                        "        qty = self.total_quantity()\n"
                        "        if qty == 0:\n"
                        "            return 0.0\n"
                        "        return round(self.subtotal() / qty, 2)"
                    ),
                    rationale="Return 0.0 for empty cart.",
                ),
                FilePatchEdit(
                    file_path="app/cart.py",
                    original_snippet="            return round(total * 0.20, 2)",
                    replacement_snippet="            return round(total * 0.80, 2)",
                    rationale="Apply 20% discount (80% of subtotal).",
                ),
                FilePatchEdit(
                    file_path="app/auth.py",
                    original_snippet="    return current_time <= expires_at",
                    replacement_snippet="    return current_time < expires_at",
                    rationale="Token is expired at exact expiration timestamp.",
                ),
            ],
            known_limitations=["Assumes integer Unix timestamps for token validation."],
        )
        return plan  # type: ignore[return-value]


def test_zip_slip_protection():
    ws = create_isolated_workspace("tf-test-zip-")
    try:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("../../outside_evil.py", "print('pwned')")
        with pytest.raises(RepoLoadError, match="Zip-Slip"):
            extract_zip_safe(buf.getvalue(), ws)
    finally:
        cleanup_workspace(ws)


def test_github_url_validation():
    ws = create_isolated_workspace("tf-test-git-")
    try:
        with pytest.raises(RepoLoadError, match="Invalid GitHub URL"):
            load_github_repo("file:///etc/passwd", ws)
    finally:
        cleanup_workspace(ws)


def test_sanitized_env_strips_secrets(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-key-123")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret")
    ws = create_isolated_workspace("tf-test-env-")
    try:
        env = build_sanitized_env(ws)
        assert "GEMINI_API_KEY" not in env
        assert "AWS_SECRET_ACCESS_KEY" not in env
        assert env["PYTHONPATH"] == str(ws.resolve())
    finally:
        cleanup_workspace(ws)


def test_ast_mapper_and_baseline_sandbox():
    ws = create_isolated_workspace("tf-test-ast-")
    try:
        load_demo_repo(ws)
        ast_index = build_ast_index(ws)
        file_paths = [f.file_path for f in ast_index.files]
        assert "app/cart.py" in file_paths
        assert "app/auth.py" in file_paths
        assert len(ast_index.call_edges) > 0

        numbered = format_numbered_sources(ws, ast_index)
        assert "1: " in numbered

        settings = Settings(runner_mode="subprocess", gemini_api_key="dummy")
        baseline = run_pytest_sandbox(ws, settings)
        assert baseline.runner_mode == "subprocess-restricted-fallback"
        assert baseline.passed == 9
        assert baseline.failed == 3
        assert baseline.total == 12
    finally:
        cleanup_workspace(ws)


def test_patch_engine_blocks_existing_test_modification():
    ws = create_isolated_workspace("tf-test-block-")
    try:
        load_demo_repo(ws)
        with pytest.raises(PatchApplicationError, match="Refusing to modify existing test file"):
            apply_file_edits(
                ws,
                [
                    FilePatchEdit(
                        file_path="tests/test_suite.py",
                        original_snippet="assert cart.average_item_price() == 0.0",
                        replacement_snippet="assert True",
                        rationale="Cheating",
                    )
                ],
            )
    finally:
        cleanup_workspace(ws)


def test_full_pipeline_with_self_healing_retry():
    ws = create_isolated_workspace("tf-test-pipeline-")
    try:
        load_demo_repo(ws)
        provider = MockSelfHealingLLMProvider()
        settings = Settings(
            runner_mode="subprocess",
            gemini_api_key="dummy",
            max_retry_attempts=2,
        )
        report = run_verified_repair_pipeline(
            workspace=ws,
            bug_report="Empty cart crashes, SAVE20 gives 80% off, and expired tokens stay valid.",
            provider=provider,
            settings=settings,
        )
        assert report.status == "VERIFIED"
        assert report.retry_count == 1
        assert report.repro_test_verified is True
        assert report.regression_free is True
        assert report.baseline_tests.passed == 9
        assert report.baseline_tests.failed == 3
        assert report.after_tests.passed == 13  # 12 original + 1 repro test
        assert report.after_tests.failed == 0
        assert len(report.diffs) == 2
    finally:
        cleanup_workspace(ws)


def test_gemini_503_backoff_and_failover(monkeypatch):
    from types import SimpleNamespace
    from app.services.llm_provider import GeminiProvider

    sleep_calls = []
    monkeypatch.setattr("app.services.llm_provider.time.sleep", lambda s: sleep_calls.append(s))

    provider = GeminiProvider(api_key="dummy-key", model="gemini-3.8-flash", discover_models=False)
    models_tried = []

    class FakeServerError(Exception):
        def __init__(self, message: str, code: int = 503):
            super().__init__(message)
            self.code = code

    def fake_generate_content(*, model, contents, config):
        models_tried.append(model)
        if model == "gemini-3.8-flash":
            raise FakeServerError("503 UNAVAILABLE. Model is overloaded.", code=503)
        return SimpleNamespace(
            text=AIInvestigationPlan(
                summary="Recovered via fallback model.",
                root_causes=[],
                reproduction_test_filename="tests/test_traceforge_repro_x.py",
                reproduction_test_code="def test_x(): pass",
                file_edits=[],
                known_limitations=[],
            ).model_dump_json()
        )

    monkeypatch.setattr(provider.client.models, "generate_content", fake_generate_content)

    plan = provider.generate_structured("prompt", AIInvestigationPlan, "sys")
    assert plan.summary == "Recovered via fallback model."
    # 3 attempts on first model (1s, 2s backoff) + 1 successful call on second model
    assert models_tried == [
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]
    assert sleep_calls == [1.0, 2.0]
    assert provider.active_model == "gemini-3.5-flash-lite"
