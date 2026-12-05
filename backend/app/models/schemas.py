"""Pydantic v2 schemas for TraceForge AI Socratic Debugging & Verification Platform."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class TestCaseResult(BaseModel):
    nodeid: str
    outcome: Literal["passed", "failed", "error", "skipped"]
    duration: float = 0.0
    traceback: Optional[str] = None


class TestRunSummary(BaseModel):
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    total: int = 0
    duration_seconds: float = 0.0
    runner_mode: Literal["docker-isolated", "subprocess-restricted-fallback"] = (
        "subprocess-restricted-fallback"
    )
    timed_out: bool = False
    raw_output: str = ""
    failures: List[TestCaseResult] = Field(default_factory=list)


class ASTSymbol(BaseModel):
    name: str
    kind: Literal["function", "class", "method"]
    file_path: str
    start_line: int
    end_line: int
    calls: List[str] = Field(default_factory=list)
    docstring: Optional[str] = None


class ASTFileNode(BaseModel):
    file_path: str
    imports: List[str] = Field(default_factory=list)
    symbols: List[ASTSymbol] = Field(default_factory=list)
    line_count: int = 0


class ASTIndex(BaseModel):
    files: List[ASTFileNode] = Field(default_factory=list)
    call_edges: List[Dict[str, str]] = Field(default_factory=list)


class SuspectedLocation(BaseModel):
    file_path: str
    function_name: str
    line_range: str
    focus_area: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.9)


class SocraticQuestion(BaseModel):
    id: int
    question: str
    target_file: str
    hint_focus: str


class ProgressiveHint(BaseModel):
    level: Literal[1, 2, 3]
    title: str
    hint: str


class EditableFile(BaseModel):
    file_path: str
    content: str


class SocraticGuidancePlan(BaseModel):
    """Structured Socratic debugging guidance from LLM (no direct fix code)."""

    issue_explanation: str
    suspected_locations: List[SuspectedLocation]
    socratic_questions: List[SocraticQuestion]
    progressive_hints: List[ProgressiveHint]
    reproduction_test_filename: str = Field(
        description="Standalone pytest filename starting with test_traceforge_repro_"
    )
    reproduction_test_code: str
    known_limitations: List[str] = Field(default_factory=list)


class FilePatchEdit(BaseModel):
    file_path: str
    original_snippet: str
    replacement_snippet: str
    rationale: str


class FileDiff(BaseModel):
    file_path: str
    unified_diff: str
    additions: int = 0
    deletions: int = 0


class StageEvent(BaseModel):
    stage: int
    name: str
    status: Literal["pending", "running", "completed", "failed"]
    detail: str = ""


class GuidedInvestigationReport(BaseModel):
    investigation_id: str
    status: Literal["GUIDED_READY", "FAILED"]
    runner_mode: Literal["docker-isolated", "subprocess-restricted-fallback"]
    baseline_tests: TestRunSummary
    repro_test_verified: bool = False
    issue_explanation: str = ""
    suspected_locations: List[SuspectedLocation] = Field(default_factory=list)
    socratic_questions: List[SocraticQuestion] = Field(default_factory=list)
    progressive_hints: List[ProgressiveHint] = Field(default_factory=list)
    reproduction_test_filename: str = ""
    reproduction_test_code: str = ""
    editable_files: List[EditableFile] = Field(default_factory=list)
    ast_index: ASTIndex = Field(default_factory=ASTIndex)
    known_limitations: List[str] = Field(default_factory=list)
    stages: List[StageEvent] = Field(default_factory=list)
    created_at: str = ""


class VerifyUserFixRequest(BaseModel):
    investigation_id: str
    source_type: Literal["demo", "github", "zip"]
    github_url: Optional[str] = None
    edited_files: List[EditableFile]
    reproduction_test_filename: str = "tests/test_traceforge_repro_user.py"
    reproduction_test_code: str = ""
    baseline_tests: Optional[TestRunSummary] = None


class VerifyUserFixResponse(BaseModel):
    investigation_id: str
    verified: bool
    status: Literal["VERIFIED", "NEEDS_WORK"]
    runner_mode: Literal["docker-isolated", "subprocess-restricted-fallback"]
    before_tests: TestRunSummary
    after_tests: TestRunSummary
    regression_free: bool
    repro_test_passed: bool
    diffs: List[FileDiff] = Field(default_factory=list)
    failing_feedback: Optional[str] = None


class MentorChatRequest(BaseModel):
    bug_report: str
    issue_explanation: str
    user_question: str
    current_code_context: Optional[str] = None


class MentorChatResponse(BaseModel):
    guidance: str


class SocraticFollowupHint(BaseModel):
    guidance: str
