"""Unit and integration tests for TraceForge AI Socratic Debugging & Verification Platform."""

import io
import zipfile
from types import SimpleNamespace
from typing import Type, TypeVar

import pytest
from pydantic import BaseModel

from app.config import Settings
from app.models.schemas import (
    EditableFile,
    FilePatchEdit,
    ProgressiveHint,
    SocraticFollowupHint,
    SocraticGuidancePlan,
    SocraticQuestion,
    SuspectedLocation,
)
from app.services.ast_mapper import build_ast_index, format_numbered_sources
from app.services.llm_provider import BaseLLMProvider, GeminiProvider
from app.services.patch_engine import (
    PatchApplicationError,
    apply_file_edits,
    run_guided_investigation_pipeline,
    verify_user_fix_in_sandbox,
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


class MockSocraticLLMProvider(BaseLLMProvider):
    """Mock Socratic provider returning guidance without leaking solution code."""

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str,
    ) -> T:
        if response_schema is SocraticFollowupHint:
            return SocraticFollowupHint(
                guidance="Check what happens to your loop counter before the continue statement."
            )  # type: ignore[return-value]

        repro_code = (
            "from app.cart import ShoppingCart\n"
            "from app.auth import is_token_valid\n"
            "from app.loop_processor import collect_valid_events\n\n"
            "def test_repro_all_bugs():\n"
            "    cart = ShoppingCart()\n"
            "    assert cart.average_item_price() == 0.0\n"
            "    cart.add_item('Monitor', 200.0, 1)\n"
            "    assert cart.apply_coupon('SAVE20') == 160.0\n"
            "    assert is_token_valid(1000, 60, 1060) is False\n"
            "    assert collect_valid_events([1, -2, 3]) == [1, 3]\n"
        )

        return SocraticGuidancePlan(
            issue_explanation=(
                "There are four distinct logic issues: an unhandled zero denominator on empty carts, "
                "an inverted coupon multiplier, an inclusive expiration boundary, and a skipped loop counter."
            ),
            suspected_locations=[
                SuspectedLocation(
                    file_path="app/cart.py",
                    function_name="ShoppingCart.average_item_price",
                    line_range="34-39",
                    focus_area="Empty cart division guard",
                    confidence=0.96,
                ),
                SuspectedLocation(
                    file_path="app/loop_processor.py",
                    function_name="collect_valid_events",
                    line_range="10-16",
                    focus_area="Loop index advancement on negative branch",
                    confidence=0.95,
                ),
            ],
            socratic_questions=[
                SocraticQuestion(
                    id=1,
                    question="What is total_quantity() when the cart has zero items?",
                    target_file="app/cart.py",
                    hint_focus="ZeroDivisionError guard",
                ),
                SocraticQuestion(
                    id=2,
                    question="If a coupon gives 20% off, what fraction of the subtotal should the customer pay?",
                    target_file="app/cart.py",
                    hint_focus="Discount math",
                ),
                SuspectedLocation and None or SocraticQuestion(
                    id=3,
                    question="When value < 0 triggers `continue`, what is the value of `idx` on the next iteration?",
                    target_file="app/loop_processor.py",
                    hint_focus="Loop progress invariant",
                ),
            ],
            progressive_hints=[
                ProgressiveHint(
                    level=1,
                    title="Conceptual Nudge",
                    hint="Trace edge cases: empty collections, exact boundary timestamps, and early `continue` branches.",
                ),
                ProgressiveHint(
                    level=2,
                    title="Logic Clue",
                    hint="SAVE20 currently computes 20% of the total instead of subtracting 20%. Also check `<=` vs `<` in auth.py.",
                ),
                ProgressiveHint(
                    level=3,
                    title="Structural Hint",
                    hint="Guard `total_quantity() == 0`, use `0.80` for SAVE20, use `<` for expiry, and increment `idx` before `continue`.",
                ),
            ],
            reproduction_test_filename="tests/test_traceforge_repro_bugs.py",
            reproduction_test_code=repro_code,
            known_limitations=["Assumes integer Unix timestamps for auth token checks."],
        )  # type: ignore[return-value]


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
        assert "app/loop_processor.py" in file_paths
        assert len(ast_index.call_edges) > 0

        numbered = format_numbered_sources(ws, ast_index)
        assert "1: " in numbered

        settings = Settings(runner_mode="subprocess", gemini_api_key="dummy")
        baseline = run_pytest_sandbox(ws, settings)
        assert baseline.runner_mode == "subprocess-restricted-fallback"
        assert baseline.passed == 11
        assert baseline.failed == 4
        assert baseline.total == 15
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


def test_guided_investigation_and_user_fix_verification():
    ws = create_isolated_workspace("tf-test-guided-")
    try:
        load_demo_repo(ws)
        provider = MockSocraticLLMProvider()
        settings = Settings(runner_mode="subprocess", gemini_api_key="dummy")

        guided = run_guided_investigation_pipeline(
            workspace=ws,
            bug_report="Empty cart crashes, SAVE20 math is wrong, token expiry off-by-one, and loop hangs.",
            provider=provider,
            settings=settings,
        )
        assert guided.status == "GUIDED_READY"
        assert guided.baseline_tests.passed == 11
        assert guided.baseline_tests.failed == 4
        assert guided.repro_test_verified is True
        assert len(guided.socratic_questions) >= 3
        assert len(guided.progressive_hints) == 3
        assert len(guided.editable_files) == 3

        # Simulate developer fixing all 3 files in the interactive editor
        fixed_files = []
        for ef in guided.editable_files:
            content = ef.content
            if ef.file_path == "app/cart.py":
                content = content.replace(
                    "return round(self.subtotal() / self.total_quantity(), 2)",
                    "qty = self.total_quantity()\n        if qty == 0:\n            return 0.0\n        return round(self.subtotal() / qty, 2)",
                ).replace("return round(total * 0.20, 2)", "return round(total * 0.80, 2)")
            elif ef.file_path == "app/auth.py":
                content = content.replace(
                    "return current_time <= expires_at",
                    "return current_time < expires_at",
                )
            elif ef.file_path == "app/loop_processor.py":
                content = content.replace(
                    "            continue",
                    "            idx += 1\n            continue",
                )
            fixed_files.append(EditableFile(file_path=ef.file_path, content=content))

        verify = verify_user_fix_in_sandbox(
            investigation_id=guided.investigation_id,
            workspace=ws,
            edited_files=fixed_files,
            repro_filename=guided.reproduction_test_filename,
            repro_code=guided.reproduction_test_code,
            settings=settings,
            provider=provider,
            baseline_tests=guided.baseline_tests,
        )
        assert verify.verified is True
        assert verify.status == "VERIFIED"
        assert verify.regression_free is True
        assert verify.repro_test_passed is True
        assert verify.after_tests.passed == 16  # 15 original + 1 repro test
        assert verify.after_tests.failed == 0
        assert len(verify.diffs) == 3
    finally:
        cleanup_workspace(ws)


def test_gemini_503_backoff_and_failover(monkeypatch):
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
            text=SocraticFollowupHint(guidance="Recovered via fallback model.").model_dump_json()
        )

    monkeypatch.setattr(provider.client.models, "generate_content", fake_generate_content)

    hint = provider.generate_structured("prompt", SocraticFollowupHint, "sys")
    assert hint.guidance == "Recovered via fallback model."
    assert models_tried == [
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]
    assert sleep_calls == [1.0, 2.0]
    assert provider.active_model == "gemini-3.5-flash-lite"
