"""Socratic AI Investigator, Follow-up Hint Generator, and Mentor Chat."""

from typing import Optional

from app.models.schemas import (
    ASTIndex,
    SocraticFollowupHint,
    SocraticGuidancePlan,
    TestRunSummary,
)
from app.services.llm_provider import BaseLLMProvider

SOCRATIC_SYSTEM_INSTRUCTION = """You are TraceForge AI, a Socratic Debugging Mentor.

CRITICAL RULE:
You MUST NEVER write, reveal, or hand over the corrected code or exact replacement snippet.
Your job is to guide the developer to discover and write the fix themselves.

Your mission:
1. `issue_explanation`: Give a clear, conceptual explanation of *what* symptom is happening and why the current behavior diverges from expectations—without stating the exact code edit.
2. `suspected_locations`: Identify the exact file paths, function names, line ranges, and focus areas where the developer should look, ranked by confidence (0.0 to 1.0).
3. `socratic_questions`: Provide 3 to 5 ordered, targeted diagnostic questions tailored to the exact bugs (e.g., division-by-zero guards, discount percentage math, boundary operators `<=` vs `<`, or loop index advancement before `continue`).
4. `progressive_hints`: Provide exactly 3 tiered hints:
   - level 1: Conceptual nudge
   - level 2: Specific logic or edge-case clue
   - level 3: Near-solution structural hint (still NO exact final code!)
5. `reproduction_test_filename` & `reproduction_test_code`: Write a standalone pytest file (starting with `test_traceforge_repro_` and ending with `.py`, in `tests/` if `tests/` exists) that FAILS on the buggy code and PASSES once the developer fixes the bugs.
6. `known_limitations`: List honest limitations or edge cases.
"""

FOLLOWUP_HINT_INSTRUCTION = """You are TraceForge AI, a Socratic Debugging Mentor.
The developer just edited the code and ran pytest, and some tests are still failing.
Provide a concise, encouraging 2-4 sentence Socratic follow-up hint based on the new traceback.
CRITICAL: Do NOT write the corrected code or exact replacement lines. Ask a guiding question or point to the specific condition/edge case that is still failing.
"""

MENTOR_CHAT_INSTRUCTION = """You are TraceForge AI, a Socratic Debugging Mentor answering a developer's question.
CRITICAL: NEVER give away the corrected code or write the fix for them.
Respond in 2-5 concise sentences with conceptual clarity and a guiding question that helps them reason through the bug themselves.
"""


def _summarize_ast(ast_index: ASTIndex) -> str:
    lines = []
    for f in ast_index.files:
        syms = ", ".join(
            f"{s.name}({s.start_line}-{s.end_line}, calls={s.calls[:5]})"
            for s in f.symbols
        )
        lines.append(
            f"- {f.file_path} ({f.line_count} lines) | imports={f.imports[:6]} | symbols=[{syms}]"
        )
    return "\n".join(lines)


def _summarize_baseline(baseline: TestRunSummary) -> str:
    failure_blocks = []
    for f in baseline.failures[:8]:
        tb = (f.traceback or "")[:1500]
        failure_blocks.append(f"FAILED {f.nodeid} ({f.outcome}):\n{tb}")
    failures_text = (
        "\n---\n".join(failure_blocks) if failure_blocks else "No baseline failures."
    )
    return (
        f"Passed: {baseline.passed}, Failed: {baseline.failed}, Errors: {baseline.errors}, "
        f"Total: {baseline.total}, Runner: {baseline.runner_mode}\n\n{failures_text}"
    )


def investigate_socratic(
    provider: BaseLLMProvider,
    bug_report: str,
    ast_index: ASTIndex,
    baseline_tests: TestRunSummary,
    numbered_sources: str,
) -> SocraticGuidancePlan:
    """Generate a SocraticGuidancePlan (no direct fix code) for the target repository."""
    prompt = f"""### BUG REPORT
{bug_report}

### AST CODEBASE STRUCTURE
{_summarize_ast(ast_index)}

### BASELINE PYTEST RESULTS
{_summarize_baseline(baseline_tests)}

### NUMBERED SOURCE FILES
{numbered_sources}

Return a valid JSON object matching the SocraticGuidancePlan schema.
Remember: NEVER include the final corrected code in explanations, questions, or hints.
"""
    plan = provider.generate_structured(
        prompt=prompt,
        response_schema=SocraticGuidancePlan,
        system_instruction=SOCRATIC_SYSTEM_INSTRUCTION,
    )
    plan.suspected_locations.sort(key=lambda loc: loc.confidence, reverse=True)
    plan.progressive_hints.sort(key=lambda h: h.level)
    return plan


def generate_followup_socratic_hint(
    provider: BaseLLMProvider,
    after_tests: TestRunSummary,
) -> str:
    """Generate a concise Socratic hint when the user's fix still fails tests."""
    failure_summary = _summarize_baseline(after_tests)
    prompt = f"""### CURRENT PYTEST FAILURE AFTER USER EDIT
{failure_summary}

Give a helpful Socratic nudge (without writing the fix code).
"""
    result = provider.generate_structured(
        prompt=prompt,
        response_schema=SocraticFollowupHint,
        system_instruction=FOLLOWUP_HINT_INSTRUCTION,
    )
    return result.guidance


def answer_mentor_question(
    provider: BaseLLMProvider,
    bug_report: str,
    issue_explanation: str,
    user_question: str,
    current_code_context: Optional[str] = None,
) -> str:
    """Answer a developer's follow-up question in Socratic style."""
    code_block = (
        f"\n### DEVELOPER'S CURRENT CODE SNIPPET\n```python\n{current_code_context[:4000]}\n```\n"
        if current_code_context
        else ""
    )
    prompt = f"""### BUG REPORT
{bug_report}

### ISSUE EXPLANATION
{issue_explanation}
{code_block}
### DEVELOPER'S QUESTION
{user_question}

Respond as a Socratic mentor without giving away the exact code fix.
"""
    result = provider.generate_structured(
        prompt=prompt,
        response_schema=SocraticFollowupHint,
        system_instruction=MENTOR_CHAT_INSTRUCTION,
    )
    return result.guidance
