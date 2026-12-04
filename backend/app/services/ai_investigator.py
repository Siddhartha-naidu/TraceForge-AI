"""Stage 4: AI Root Cause Analysis, Reproduction Test & Patch Generation."""

import json
from typing import Optional

from app.models.schemas import (
    AIInvestigationPlan,
    ASTIndex,
    TestRunSummary,
)
from app.services.llm_provider import BaseLLMProvider

SYSTEM_INSTRUCTION = """You are TraceForge AI, an autonomous root-cause analysis and verified code repair engine.

Your mission:
1. Analyze the bug report, AST symbol/call graph, baseline pytest failures, and numbered source code.
2. Identify and rank the suspected root causes with exact file paths, function/method names, line numbers, and realistic confidence scores (0.0 to 1.0).
3. Write a standalone pytest reproduction test file (filename MUST start with `test_traceforge_repro_` and end with `.py`, placed in `tests/` if a `tests/` directory exists, otherwise at repo root) that FAILS on the buggy codebase and PASSES after your fix.
4. Propose minimal, clean, surgical `file_edits` using exact verbatim `original_snippet` and `replacement_snippet` strings from the source files.
5. NEVER modify existing test files or existing test assertions. Only edit application/library source files.
6. Be honest about `known_limitations` (e.g., edge cases not covered, assumptions made, external dependencies).
"""


def _summarize_ast(ast_index: ASTIndex) -> str:
    lines = []
    for f in ast_index.files:
        syms = ", ".join(
            f"{s.name}({s.start_line}-{s.end_line}, calls={s.calls[:5]})"
            for s in f.symbols
        )
        lines.append(f"- {f.file_path} ({f.line_count} lines) | imports={f.imports[:6]} | symbols=[{syms}]")
    return "\n".join(lines)


def _summarize_baseline(baseline: TestRunSummary) -> str:
    failure_blocks = []
    for f in baseline.failures[:8]:
        tb = (f.traceback or "")[:1500]
        failure_blocks.append(f"FAILED {f.nodeid} ({f.outcome}):\n{tb}")
    failures_text = "\n---\n".join(failure_blocks) if failure_blocks else "No baseline failures."
    return (
        f"Passed: {baseline.passed}, Failed: {baseline.failed}, Errors: {baseline.errors}, "
        f"Total: {baseline.total}, Runner: {baseline.runner_mode}\n\n{failures_text}"
    )


def investigate_codebase(
    provider: BaseLLMProvider,
    bug_report: str,
    ast_index: ASTIndex,
    baseline_tests: TestRunSummary,
    numbered_sources: str,
    previous_attempt_error: Optional[str] = None,
) -> AIInvestigationPlan:
    """Invoke the configured LLM provider to produce a structured repair plan."""
    retry_section = ""
    if previous_attempt_error:
        retry_section = f"""
### PREVIOUS REPAIR ATTEMPT FAILED VERIFICATION
Your previous patch or reproduction test failed during sandbox verification.
Analyze the error below and fix your `file_edits` and/or `reproduction_test_code`:
```
{previous_attempt_error[:4000]}
```
"""

    prompt = f"""### BUG REPORT
{bug_report}

### AST CODEBASE STRUCTURE
{_summarize_ast(ast_index)}

### BASELINE PYTEST RESULTS
{_summarize_baseline(baseline_tests)}
{retry_section}
### NUMBERED SOURCE FILES
{numbered_sources}

Return a valid JSON object matching the AIInvestigationPlan schema.
Ensure `original_snippet` matches the exact indentation and lines in the target file.
"""

    plan = provider.generate_structured(
        prompt=prompt,
        response_schema=AIInvestigationPlan,
        system_instruction=SYSTEM_INSTRUCTION,
    )
    # Sort root causes by confidence descending
    plan.root_causes.sort(key=lambda rc: rc.confidence, reverse=True)
    return plan
