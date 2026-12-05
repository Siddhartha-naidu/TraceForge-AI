# Software Requirements Specification (SRS) — TraceForge AI

## 1. Introduction
### 1.1 Purpose
**TraceForge AI** ("Don't just hand over the fix. Guide developers to discover and prove it themselves.") is a **Socratic Guided Debugging & Learning Platform** with executable sandbox verification. Given a Python codebase and a natural-language bug report, TraceForge AI indexes the AST, establishes a failing `pytest` baseline, generates Socratic diagnostic questions and 3-tier progressive hints (without revealing the solution code), and lets the developer edit and verify their own fix in an isolated sandbox.

### 1.2 Scope
- **Target Languages:** Python 3.11+ repositories with `pytest` test suites.
- **Ingestion Modes:** Built-in Demo Repository (4-Bug Suite & Infinite Loop Bug presets), public GitHub URL, or `.zip` archive upload.
- **Verification Guarantee:** A user's fix is marked `VERIFIED` if and only if `failed == 0`, `errors == 0`, `not timed_out`, `after_tests.passed >= before_tests.passed`, and the generated reproduction test passes.

## 2. Functional Requirements
- **FR-1 Workspace Ingestion:** Safely clone public GitHub URLs or extract uploaded ZIPs (Zip-Slip & symlink protected) into isolated temporary workspaces.
- **FR-2 AST Codebase Intelligence:** Parse all `.py` files using Python's `ast` module to extract imports, classes, functions, methods, line ranges, and call-graph edges.
- **FR-3 Baseline Test Execution:** Run `pytest --json-report` to establish the initial pass/fail baseline and capture exact failure tracebacks (including per-test timeouts for infinite-loop detection).
- **FR-4 Socratic Diagnosis & Guidance:** Use `GeminiProvider` with structured `SocraticGuidancePlan` outputs to produce:
  - `issue_explanation` (conceptual, no solution code),
  - `suspected_locations` (file, function, line range, confidence),
  - `socratic_questions` (3–5 targeted diagnostic questions),
  - `progressive_hints` (3 tiered hints: conceptual nudge, logic clue, structural hint),
  - `reproduction_test_code` (`test_traceforge_repro_*` failing on buggy code).
- **FR-5 Interactive User Code Editor & Mentor Chat:** Allow developers to edit target source files directly in the browser, unlock hints progressively, and ask follow-up Socratic questions via `POST /api/mentor-chat`.
- **FR-6 User-Fix Sandbox Verification:** `POST /api/verify-user-fix` applies the developer's own edits (blocking edits to existing test files), computes `difflib.unified_diff`, runs the full `pytest` suite, and returns Before vs. After metrics or a follow-up Socratic hint if tests still fail.

## 3. Non-Functional & Security Requirements
- **NFR-1 Secret Hygiene:** `GEMINI_API_KEY` is stored exclusively in `backend/.env`, never exposed to the frontend, logs, or sandbox subprocesses.
- **NFR-2 Dual-Mode Sandbox Isolation:** `docker-isolated` (`--network none`, `--memory 256m`, `--cpus 0.5`, `--pids-limit 64`) with automatic `subprocess-restricted-fallback` (secret-stripped env + 25s timeout).
- **NFR-3 Zip-Slip & Test-Tampering Protection:** Blocks ZIP path traversal, symlinks, and edits to existing test files.
