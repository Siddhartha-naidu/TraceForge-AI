# System Architecture — TraceForge AI

## 1. High-Level Overview
TraceForge AI is a monorepo full-stack Socratic debugging platform:
- **Frontend (`frontend/`):** Next.js (App Router), TypeScript, Tailwind CSS, Lucide Icons, GPU-accelerated `InteractiveBackground`, `SocraticCoachPanel`, and `UserFixEditor`.
- **Backend (`backend/`):** FastAPI, Uvicorn, Pydantic v2, `google-genai`, `pytest`, `pytest-json-report`.
- **Demo Target (`demo-target-repo/`):** Pre-loaded Python package (`app/cart.py`, `app/auth.py`, `app/loop_processor.py`, `tests/test_suite.py`) with 4 intentional bugs (11/15 passing initially, 15/15 + repro passing after user repair).

## 2. Guided Debugging & Verification Flow
```text
[User Input: Demo (4-Bug / Infinite Loop) / GitHub / ZIP + Bug Report]
   │
   ▼
1. Workspace Ingestion (repo_loader.py)
   └─ Isolated temp dir + Zip-Slip & URL validation
   │
   ▼
2. AST Codebase Intelligence (ast_mapper.py)
   └─ Python ast.parse -> ASTIndex + editable source files
   │
   ▼
3. Baseline Test Execution (sandbox_runner.py)
   └─ pytest --json-report -> baseline_tests (11 passed, 4 failed)
   │
   ▼
4. Socratic Diagnosis & Hints (ai_investigator.py)
   └─ GeminiProvider -> SocraticGuidancePlan (NO fix code!)
      ├─ Conceptual issue explanation & suspected locations
      ├─ 3-5 Socratic diagnostic questions + 3-tier progressive hints
      └─ Standalone test_traceforge_repro_* test (verified failing on baseline)
   │
   ▼
5. Interactive User Fix & Sandbox Verification (UserFixEditor + /api/verify-user-fix)
   ├─ Developer edits target files & optionally queries /api/mentor-chat
   ├─ Backend blocks test-file edits, computes user's unified diffs
   └─ Runs pytest in sandbox -> VERIFIED (16/16) or NEEDS_WORK + follow-up Socratic hint
```
