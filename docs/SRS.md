# Software Requirements Specification (SRS) — TraceForge AI

## 1. Introduction
### 1.1 Purpose
**TraceForge AI** ("Don't just fix the bug. Prove why it was broken.") is an Autonomous Bug Investigation & Verified Code Repair Platform. Given a Python codebase and a natural-language bug report, TraceForge AI locates root causes via Python AST intelligence, generates a failing `pytest` reproduction test, synthesizes minimal code patches via Gemini, and verifies the repair in an isolated sandbox with zero test regressions.

### 1.2 Scope
- **Target Languages:** Python 3.11+ repositories with `pytest` test suites.
- **Ingestion Modes:** Built-in Demo Repository, public GitHub repository URL (`https://github.com/<owner>/<repo>`), or `.zip` archive upload.
- **Verification Guarantee:** A patch is marked `VERIFIED` if and only if `failed == 0`, `errors == 0`, `not timed_out`, and `after_tests.passed >= baseline_tests.passed`.

## 2. Functional Requirements
- **FR-1 Workspace Ingestion:** Clone public GitHub URLs (`git clone --depth 1`) or extract uploaded ZIP archives with strict Zip-Slip path traversal and symlink protection into an isolated temporary directory.
- **FR-2 AST Codebase Intelligence:** Parse all `.py` files using Python's `ast` module to extract imports, classes, functions, methods, line ranges, and call-graph edges.
- **FR-3 Baseline Test Execution:** Run `pytest --json-report` to establish the initial pass/fail baseline and capture exact failure tracebacks.
- **FR-4 AI Root Cause & Patch Generation:** Use `BaseLLMProvider` (`GeminiProvider` with `google-genai` and `gemini-2.5-flash`) with structured Pydantic JSON outputs to rank root causes, generate a standalone `test_traceforge_repro_*` test, and propose minimal source-file edits.
- **FR-5 Patch Application & Unified Diff:** Apply candidate edits to non-test files only, blocking any modification to existing test files/assertions, and compute standard unified diffs (`difflib.unified_diff`).
- **FR-6 Executable Verification & Self-Healing Retry Loop:** Re-run the full `pytest` suite against the patched workspace. If verification fails, feed the failure traceback back to the LLM for up to 2 self-healing retry attempts.
- **FR-7 Explainable Repair Report:** Return and display Before vs. After test metrics, runner mode (`docker-isolated` or `subprocess-restricted-fallback`), ranked root causes, syntax-highlighted diffs, reproduction test code, regression status, and honest known limitations.

## 3. Non-Functional & Security Requirements
- **NFR-1 Secret Hygiene:** `GEMINI_API_KEY` is stored exclusively in `backend/.env`, never exposed to the frontend, logs, or sandbox subprocesses.
- **NFR-2 Dual-Mode Sandbox Isolation:**
  - Primary (`docker-isolated`): `python:3.11-slim` container with `--network none`, `--memory 256m`, `--cpus 0.5`, `--pids-limit 64`, and strict timeout.
  - Fallback (`subprocess-restricted-fallback`): Strips all host secrets from `os.environ`, enforces `PYTHONPATH` isolation, and enforces a 25-second timeout.
- **NFR-3 Zip-Slip & Path Traversal Protection:** All ZIP entries and patch target paths are resolved and verified to stay strictly within the isolated workspace root.
