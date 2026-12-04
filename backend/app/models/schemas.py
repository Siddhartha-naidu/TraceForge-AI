"""Pydantic v2 schemas for TraceForge AI API and LLM structured outputs."""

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


class RootCauseCandidate(BaseModel):
    file_path: str
    function_name: str
    line_start: int
    line_end: int
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str


class FilePatchEdit(BaseModel):
    file_path: str
    original_snippet: str
    replacement_snippet: str
    rationale: str


class AIInvestigationPlan(BaseModel):
    summary: str
    root_causes: List[RootCauseCandidate]
    reproduction_test_filename: str = Field(
        description="Standalone pytest filename starting with test_traceforge_repro_"
    )
    reproduction_test_code: str
    file_edits: List[FilePatchEdit]
    known_limitations: List[str] = Field(default_factory=list)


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


class InvestigationReport(BaseModel):
    investigation_id: str
    status: Literal["VERIFIED", "FAILED", "UNVERIFIED"]
    runner_mode: Literal["docker-isolated", "subprocess-restricted-fallback"]
    baseline_tests: TestRunSummary
    repro_test_verified: bool = False
    after_tests: TestRunSummary
    regression_free: bool = False
    retry_count: int = 0
    root_causes: List[RootCauseCandidate] = Field(default_factory=list)
    reproduction_test_filename: str = ""
    reproduction_test_code: str = ""
    diffs: List[FileDiff] = Field(default_factory=list)
    ast_index: ASTIndex = Field(default_factory=ASTIndex)
    known_limitations: List[str] = Field(default_factory=list)
    summary: str = ""
    stages: List[StageEvent] = Field(default_factory=list)
    created_at: str = ""
