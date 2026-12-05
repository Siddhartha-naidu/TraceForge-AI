"""Safe file patching, unified diff generation, and Socratic verification engine."""

import difflib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional

from app.config import Settings
from app.models.schemas import (
    ASTIndex,
    EditableFile,
    FileDiff,
    FilePatchEdit,
    GuidedInvestigationReport,
    SocraticGuidancePlan,
    StageEvent,
    TestRunSummary,
    VerifyUserFixResponse,
)
from app.services.ai_investigator import (
    generate_followup_socratic_hint,
    investigate_socratic,
)
from app.services.ast_mapper import build_ast_index, format_numbered_sources
from app.services.llm_provider import BaseLLMProvider
from app.services.sandbox_runner import resolve_runner_mode, run_pytest_sandbox


class PatchApplicationError(ValueError):
    """Raised when a patch or user edit cannot be safely applied."""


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
    base = Path((proposed_name or "test_traceforge_repro_bug.py").replace("\\", "/")).name
    if not base.startswith("test_traceforge_repro_"):
        base = f"test_traceforge_repro_{base}"
    if not base.endswith(".py"):
        base = f"{base}.py"
    if (workspace / "tests").is_dir():
        return f"tests/{base}"
    return base


def _compute_unified_diff(rel_path: str, old_text: str, new_text: str) -> FileDiff:
    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
            lineterm="",
        )
    )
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
    return FileDiff(
        file_path=rel_path,
        unified_diff=formatted_diff,
        additions=additions,
        deletions=deletions,
    )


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
        diffs.append(_compute_unified_diff(rel_path, old_text, new_text))

    return diffs


def apply_user_edits_and_diff(
    workspace: Path, edited_files: List[EditableFile]
) -> List[FileDiff]:
    """Apply user-submitted file contents to `workspace` and return diffs for changed files."""
    workspace_root = workspace.resolve()
    diffs: List[FileDiff] = []

    for ef in edited_files:
        rel_path = ef.file_path.replace("\\", "/").lstrip("./")
        if is_existing_test_file(rel_path):
            raise PatchApplicationError(
                f"Refusing to modify existing test file: {rel_path}"
            )

        target_path = (workspace_root / rel_path).resolve()
        if workspace_root not in target_path.parents:
            raise PatchApplicationError(
                f"Path traversal blocked in user edit: {ef.file_path}"
            )
        if not target_path.is_file():
            raise PatchApplicationError(f"Target file does not exist: {rel_path}")

        old_text = target_path.read_text(encoding="utf-8")
        new_text = ef.content
        if old_text != new_text:
            target_path.write_text(new_text, encoding="utf-8")
            diffs.append(_compute_unified_diff(rel_path, old_text, new_text))

    return diffs


def collect_editable_files(
    workspace: Path, ast_index: ASTIndex
) -> List[EditableFile]:
    """Collect non-test Python source files for the frontend interactive editor."""
    editable: List[EditableFile] = []
    for file_node in ast_index.files:
        if is_existing_test_file(file_node.file_path):
            continue
        if file_node.file_path.endswith("__init__.py") and file_node.line_count <= 2:
            continue
        full_path = workspace / file_node.file_path
        try:
            content = full_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        editable.append(EditableFile(file_path=file_node.file_path, content=content))
    return editable


def run_guided_investigation_pipeline(
    workspace: Path,
    bug_report: str,
    provider: BaseLLMProvider,
    settings: Settings,
    on_stage: Optional[Callable[[StageEvent], None]] = None,
    investigation_id: Optional[str] = None,
) -> GuidedInvestigationReport:
    """Execute Socratic Guided Investigation (AST + Baseline + Repro Test + Guidance)."""
    inv_id = investigation_id or f"tf-{uuid.uuid4().hex[:10]}"
    stages: List[StageEvent] = []

    def emit(stage: int, name: str, status: str, detail: str = "") -> None:
        event = StageEvent(stage=stage, name=name, status=status, detail=detail)  # type: ignore[arg-type]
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
    editable_files = collect_editable_files(workspace, ast_index)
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

    # Stage 4: Socratic Diagnosis & Repro Test Generation
    emit(
        4,
        "Socratic Diagnosis & Hints",
        "running",
        "Generating diagnostic questions, progressive hints & reproduction test...",
    )
    plan: SocraticGuidancePlan = investigate_socratic(
        provider=provider,
        bug_report=bug_report,
        ast_index=ast_index,
        baseline_tests=baseline_tests,
        numbered_sources=numbered_sources,
    )

    repro_rel_path = _sanitize_repro_filename(
        workspace, plan.reproduction_test_filename
    )
    repro_full_path = workspace / repro_rel_path
    repro_full_path.parent.mkdir(parents=True, exist_ok=True)
    repro_full_path.write_text(plan.reproduction_test_code, encoding="utf-8")

    repro_run = run_pytest_sandbox(workspace, settings, target_path=repro_rel_path)
    repro_verified = repro_run.failed > 0 or repro_run.errors > 0
    repro_full_path.unlink(missing_ok=True)

    emit(
        4,
        "Socratic Diagnosis & Hints",
        "completed",
        f"Prepared {len(plan.socratic_questions)} diagnostic questions & {len(plan.progressive_hints)} tiered hints.",
    )

    emit(
        5,
        "User Fix & Sandbox Verification",
        "pending",
        "Edit the source code in the workbench and click 'Run Sandbox & Verify My Fix'.",
    )

    return GuidedInvestigationReport(
        investigation_id=inv_id,
        status="GUIDED_READY",
        runner_mode=runner_mode,
        baseline_tests=baseline_tests,
        repro_test_verified=repro_verified,
        issue_explanation=plan.issue_explanation,
        suspected_locations=plan.suspected_locations,
        socratic_questions=plan.socratic_questions,
        progressive_hints=plan.progressive_hints,
        reproduction_test_filename=repro_rel_path,
        reproduction_test_code=plan.reproduction_test_code,
        editable_files=editable_files,
        ast_index=ast_index,
        known_limitations=plan.known_limitations,
        stages=stages,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def verify_user_fix_in_sandbox(
    investigation_id: str,
    workspace: Path,
    edited_files: List[EditableFile],
    repro_filename: str,
    repro_code: str,
    settings: Settings,
    provider: Optional[BaseLLMProvider] = None,
    baseline_tests: Optional[TestRunSummary] = None,
) -> VerifyUserFixResponse:
    """Apply the user's edited code to `workspace`, run pytest, and return verification proof."""
    runner_mode = resolve_runner_mode(settings)
    before_tests = baseline_tests or run_pytest_sandbox(workspace, settings)

    diffs = apply_user_edits_and_diff(workspace, edited_files)

    repro_rel = ""
    if repro_code.strip():
        repro_rel = _sanitize_repro_filename(workspace, repro_filename)
        repro_path = workspace / repro_rel
        repro_path.parent.mkdir(parents=True, exist_ok=True)
        repro_path.write_text(repro_code, encoding="utf-8")

    after_tests = run_pytest_sandbox(workspace, settings)

    repro_passed = True
    if repro_rel:
        repro_run = run_pytest_sandbox(workspace, settings, target_path=repro_rel)
        repro_passed = (
            repro_run.passed > 0
            and repro_run.failed == 0
            and repro_run.errors == 0
            and not repro_run.timed_out
        )

    regression_free = (
        not after_tests.timed_out
        and after_tests.failed == 0
        and after_tests.errors == 0
        and after_tests.passed >= before_tests.passed
    )
    verified = regression_free and repro_passed

    failing_feedback: Optional[str] = None
    if not verified:
        if provider is not None:
            try:
                failing_feedback = generate_followup_socratic_hint(provider, after_tests)
            except Exception:
                failing_feedback = None
        if not failing_feedback:
            failing_feedback = (
                f"{after_tests.failed} test(s) and {after_tests.errors} error(s) still remain. "
                "Inspect the failure tracebacks and check your edge-case conditions."
            )

    return VerifyUserFixResponse(
        investigation_id=investigation_id,
        verified=verified,
        status="VERIFIED" if verified else "NEEDS_WORK",
        runner_mode=runner_mode,
        before_tests=before_tests,
        after_tests=after_tests,
        regression_free=regression_free,
        repro_test_passed=repro_passed,
        diffs=diffs,
        failing_feedback=failing_feedback,
    )
