# System Architecture — TraceForge AI

## 1. High-Level Overview
TraceForge AI is a monorepo full-stack platform consisting of:
- **Frontend (`frontend/`):** Next.js (App Router), TypeScript, Tailwind CSS, Lucide Icons. Streams real-time 7-stage progress via Server-Sent Events (`/api/investigate/stream`).
- **Backend (`backend/`):** FastAPI, Uvicorn, Pydantic v2, `google-genai`, `pytest`, `pytest-json-report`.
- **Demo Target (`demo-target-repo/`):** Pre-loaded Python package (`app/cart.py`, `app/auth.py`, `tests/test_suite.py`) with 3 intentional bugs (9/12 tests passing initially, 12/12 + repro passing after repair).

## 2. 7-Stage Pipeline Data Flow
```text
[User Input: Demo / GitHub / ZIP + Bug Report]
   │
   ▼
1. Workspace Ingestion (repo_loader.py)
   └─ Isolated temp dir (/tmp/traceforge-*) + Zip-Slip & URL validation
   │
   ▼
2. AST Codebase Intelligence (ast_mapper.py)
   └─ Python ast.parse -> ASTIndex (files, imports, symbols, call_edges) + numbered source
   │
   ▼
3. Baseline Test Execution (sandbox_runner.py)
   └─ pytest --json-report -> baseline_tests (passed, failed, tracebacks)
   │
   ▼  ┌──────────────────────────────────────────────────────────┐
4. AI Root Cause & Patch Generation (ai_investigator.py)         │
   └─ GeminiProvider (gemini-2.5-flash) -> AIInvestigationPlan   │
   │                                                             │
   ▼                                                             │ Self-Healing
5. Patch Application & Unified Diff (patch_engine.py)            │ Retry Loop
   └─ Blocks test-file edits, applies snippets, difflib diffs    │ (up to 2 retries)
   │                                                             │
   ▼                                                             │
6. Executable Verification (sandbox_runner.py)                   │
   └─ Verifies repro test (fail before -> pass after) & full     │
      pytest suite (failed == 0 && passed >= baseline.passed) ───┘
   │
   ▼
7. Explainable Repair Report (main.py -> Frontend)
   └─ Returns InvestigationReport JSON / SSE stream
```

## 3. Dual-Mode Sandbox Security Model
| Control | `docker-isolated` (Primary) | `subprocess-restricted-fallback` (Fallback) |
| :--- | :--- | :--- |
| Network | `--network none` | Host process isolation |
| Memory / CPU | `--memory 256m`, `--cpus 0.5` | OS process limits |
| PIDs | `--pids-limit 64` | Single pytest process tree |
| Env Secrets | Container has no host env | `build_sanitized_env()` strips `GEMINI_API_KEY` & all host secrets |
| Timeout | `SANDBOX_TIMEOUT_SECONDS` (25s) | `subprocess.run(..., timeout=25)` |
