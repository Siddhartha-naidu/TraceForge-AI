"""Stage 5 & 6: Safe file patching, unified diff generation & self-healing retry loop."""

import difflib
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional

from app.config import Settings
from app.models.schemas import (
    AIInvestigationPlan,
    ASTIndex,
    FileDiff,
    FilePatchEdit,
    InvestigationReport,
    StageEvent,
    TestRunSummary,
)
from app.services.ai_investigator import investigate_codebase
from app.services.ast_mapper import build_ast_index, format_numbered_sources
from app.services.llm_provider import BaseLLMProvider
from app.services.sandbox_runner import resolve_runner_mode, run_pytest_sandbox


class PatchApplicationError(ValueError):
    """Raised when a patch cannot be safely applied."""


def is_existing_test_file(rel_path: str) -> bool:
    """Return True if `rel_path` appears to be an existing test file."""
    normalized = rel_path.replace("\\", "/").lstrip("./")
    parts = normalized.split("/")
    filename = parts[-1]
    if "tests" in parts[:-1] or "test" in parts[:-1]:
        return True
    if filename.startswith("test_") or filename.endswith("_test.py"):
        return True
    return False


def _sanitize_repro_filename(workspace: Path, proposed_name: str) -> str:
    """Ensure the generated reproduction test filename is safe and follows naming rules."""
    base = Path(proposed_name.replace("\\", "/")).name
    if not base.startswith("test_traceforge_repro_"):
        base = f"test_traceforge_repro_{base}"
    if not base.endswith(".py"):
        base = f"{base}.py"
    if (workspace / "tests").is_dir():
        return f"tests/{base}"
    return base


def apply_file_edits(workspace: Path, edits: List[FilePatchEdit]) -> List[FileDiff]:
    """Apply `FilePatchEdit` items to `workspace` and compute unified diffs."""
    workspace_root = workspace.resolve()
    original_contents: dict[str, str] = {}
    updated_contents: dict[str, str] = {}

    for edit in edits:
        rel_path = edit.file_path.replace("\\", "/").lstrip("./")
        if is_existing_test_file(rel_path):
            raise PatchApplicationError(
                f"Refusing to modify existing test file: {rel_path}"
            )

        target_path = (workspace_root / rel_path).resolve()
        if workspace_root not in target_path.parents:
            raise PatchApplicationError(
                f"Path traversal blocked in patch edit: {edit.file_path}"
            )
        if not target_path.is_file():
            raise PatchApplicationError(f"Target file does not exist: {rel_path}")

        if rel_path not in original_contents:
            text = target_path.read_text(encoding="utf-8")
            original_contents[rel_path] = text
            updated_contents[rel_path] = text

        current = updated_contents[rel_path]
        if edit.original_snippet not in current:
            raise PatchApplicationError(
                f"original_snippet not found verbatim in {rel_path}"
            )

        updated_contents[rel_path] = current.replace(
            edit.original_snippet, edit.replacement_snippet, 1
        )

    diffs: List[FileDiff] = []
    for rel_path, new_text in updated_contents.items():
        old_text = original_contents[rel_path]
        target_path = workspace_root / rel_path
        target_path.write_text(new_text, encoding="utf-8")

        diff_lines = list(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
                lineterm="",
            )
        )
        # Ensure clean newline joining
        formatted_diff = "\n".join(line.rstrip("\r\n") for line in diff_lines)
        additions = sum(
            1
            for line in diff_lines
            if line.startswith("+") and not line.startswith("+++")
        )
        deletions = sum(
            1
            for line in diff_lines
            if line.startswith("-") and not line.startswith("---")
        )
        diffs.append(
            FileDiff(
                file_path=rel_path,
                unified_diff=formatted_diff,
                additions=additions,
                deletions=deletions,
            )
        )

    return diffs


def _format_failure_feedback(summary: TestRunSummary) -> str:
    parts = [
        f"Pytest summary: passed={summary.passed}, failed={summary.failed}, errors={summary.errors}, timed_out={summary.timed_out}"
    ]
    for f in summary.failures[:5]:
        parts.append(f"FAILED {f.nodeid}:\n{(f.traceback or '')[:1500]}")
    if not summary.failures and summary.raw_output:
        parts.append(summary.raw_output[:2000])
    return "\n\n".join(parts)


def run_verified_repair_pipeline(
    workspace: Path,
    bug_report: str,
    provider: BaseLLMProvider,
    settings: Settings,
    on_stage: Optional[Callable[[StageEvent], None]] = None,
) -> InvestigationReport:
    """Execute Stages 2-7 on an already-ingested workspace."""
    investigation_id = f"tf-{uuid.uuid4().hex[:10]}"
    stages: List[StageEvent] = []

    def emit(stage: int, name: str, status: str, detail: str = "") -> None:
        event = StageEvent(stage=stage, name=name, status=status, detail=detail)  # type: ignore[arg-type]
        # Replace existing stage entry if present, else append
        for idx, existing in enumerate(stages):
            if existing.stage == stage:
                stages[idx] = event
                break
        else:
            stages.append(event)
        if on_stage:
            on_stage(event)

    emit(1, "Workspace Ingestion", "completed", "Isolated workspace ready.")

    # Stage 2: AST Codebase Intelligence
    emit(2, "AST Codebase Intelligence", "running", "Parsing Python AST & call graph...")
    ast_index: ASTIndex = build_ast_index(workspace)
    numbered_sources = format_numbered_sources(workspace, ast_index)
    emit(
        2,
        "AST Codebase Intelligence",
        "completed",
        f"Indexed {len(ast_index.files)} Python files and {len(ast_index.call_edges)} call edges.",
    )

    # Stage 3: Baseline Test Execution
    emit(3, "Baseline Test Execution", "running", "Running baseline pytest suite...")
    runner_mode = resolve_runner_mode(settings)
    baseline_tests = run_pytest_sandbox(workspace, settings)
    emit(
        3,
        "Baseline Test Execution",
        "completed",
        f"Baseline ({runner_mode}): {baseline_tests.passed} passed, {baseline_tests.failed} failed, {baseline_tests.errors} errors.",
    )

    # Keep a clean pristine copy of the baseline workspace for retries & repro verification
    pristine_backup = workspace.parent / f"{workspace.name}_pristine"
    if pristine_backup.exists():
        shutil.rmtree(pristine_backup, ignore_errors=True)
    shutil.copytree(workspace, pristine_backup)

    max_retries = max(0, settings.max_retry_attempts)
    previous_error: Optional[str] = None
    final_plan: Optional[AIInvestigationPlan] = None
    final_diffs: List[FileDiff] = []
    final_after_tests: Optional[TestRunSummary] = None
    repro_rel_path = ""
    repro_verified = False
    retry_count = 0
    verified = False

    try:
        for attempt in range(max_retries + 1):
            retry_count = attempt
            attempt_label = "initial pass" if attempt == 0 else f"self-healing retry {attempt}/{max_retries}"

            # Reset workspace from pristine backup before each attempt
            for item in list(workspace.iterdir()):
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
            shutil.copytree(pristine_backup, workspace, dirs_exist_ok=True)

            # Stage 4: AI Root Cause & Patch Generation
            emit(
                4,
                "AI Root Cause & Patch Generation",
                "running",
                f"Analyzing root causes & generating repair ({attempt_label})...",
            )
            plan = investigate_codebase(
                provider=provider,
                bug_report=bug_report,
                ast_index=ast_index,
                baseline_tests=baseline_tests,
                numbered_sources=numbered_sources,
                previous_attempt_error=previous_error,
            )
            final_plan = plan
            emit(
                4,
                "AI Root Cause & Patch Generation",
                "completed",
                f"Identified {len(plan.root_causes)} root cause(s) and {len(plan.file_edits)} file edit(s).",
            )

            # Verify reproduction test fails on baseline before patching
            repro_rel_path = _sanitize_repro_filename(
                workspace, plan.reproduction_test_filename
            )
            repro_full_path = workspace / repro_rel_path
            repro_full_path.parent.mkdir(parents=True, exist_ok=True)
            repro_full_path.write_text(plan.reproduction_test_code, encoding="utf-8")

            repro_baseline_run = run_pytest_sandbox(
                workspace, settings, target_path=repro_rel_path
            )
            repro_fails_on_buggy = (
                repro_baseline_run.failed > 0 or repro_baseline_run.errors > 0
            )

            # Stage 5: Patch Application & Unified Diff
            emit(
                5,
                "Patch Application & Unified Diff",
                "running",
                f"Applying {len(plan.file_edits)} patch edit(s)...",
            )
            try:
                final_diffs = apply_file_edits(workspace, plan.file_edits)
            except PatchApplicationError as exc:
                previous_error = f"Patch application error: {exc}"
                emit(5, "Patch Application & Unified Diff", "failed", str(exc))
                continue

            emit(
                5,
                "Patch Application & Unified Diff",
                "completed",
                f"Applied patches across {len(final_diffs)} file(s).",
            )

            # Stage 6: Executable Verification & Self-Healing Retry Loop
            emit(
                6,
                "Executable Verification",
                "running",
                f"Running full pytest suite on patched workspace ({attempt_label})...",
            )
            after_tests = run_pytest_sandbox(workspace, settings)
            final_after_tests = after_tests

            repro_after_run = run_pytest_sandbox(
                workspace, settings, target_path=repro_rel_path
            )
            repro_passes_after_fix = (
                repro_after_run.passed > 0
                and repro_after_run.failed == 0
                and repro_after_run.errors == 0
            )
            repro_verified = repro_fails_on_buggy and repro_passes_after_fix

            regression_free = (
                not after_tests.timed_out
                and after_tests.failed == 0
                and after_tests.errors == 0
                and after_tests.passed >= baseline_tests.passed
            )

            if regression_free:
                verified = True
                emit(
                    6,
                    "Executable Verification",
                    "completed",
                    f"VERIFIED: {after_tests.passed} passed, 0 failed (repro verified={repro_verified}).",
                )
                break
            else:
                previous_error = _format_failure_feedback(after_tests)
                emit(
                    6,
                    "Executable Verification",
                    "failed" if attempt == max_retries else "running",
                    f"Attempt failed ({after_tests.failed} failed, {after_tests.errors} errors). Retrying..."
                    if attempt < max_retries
                    else f"Verification failed after {max_retries} retries.",
                )
    finally:
        if pristine_backup.exists():
            shutil.rmtree(pristine_backup, ignore_errors=True)

    # Stage 7: Explainable Repair Report
    status = "VERIFIED" if verified else "FAILED"
    emit(
        7,
        "Explainable Repair Report",
        "completed" if verified else "failed",
        f"Final status: {status}",
    )

    if final_after_tests is None:
        final_after_tests = TestRunSummary(runner_mode=runner_mode)

    return InvestigationReport(
        investigation_id=investigation_id,
        status=status,  # type: ignore[arg-type]
        runner_mode=runner_mode,
        baseline_tests=baseline_tests,
        repro_test_verified=repro_verified,
        after_tests=final_after_tests,
        regression_free=verified,
        retry_count=retry_count,
        root_causes=final_plan.root_causes if final_plan else [],
        reproduction_test_filename=repro_rel_path,
        reproduction_test_code=final_plan.reproduction_test_code if final_plan else "",
        diffs=final_diffs,
        ast_index=ast_index,
        known_limitations=final_plan.known_limitations if final_plan else [],
        summary=final_plan.summary if final_plan else "Investigation did not complete.",
        stages=stages,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
