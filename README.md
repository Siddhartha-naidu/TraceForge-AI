# TraceForge AI

> **"Don't just fix the bug. Prove why it was broken."**

**TraceForge AI** is an Autonomous Bug Investigation & Verified Code Repair Platform. Given a Python codebase (via 1-Click Demo, public GitHub URL, or ZIP upload) and a natural-language bug report, it executes a **7-stage verified repair pipeline** that locates root causes, proves the bug with a standalone reproduction test, synthesizes minimal patches, and verifies zero regressions in an isolated sandbox.

---

## Architecture & 7-Stage Pipeline

1. **Workspace Ingestion (`repo_loader.py`):** Clones a public GitHub repo or extracts an uploaded ZIP (with Zip-Slip & symlink protection) into an isolated temporary workspace.
2. **AST Codebase Intelligence (`ast_mapper.py`):** Parses Python files with `ast` to extract symbols, line ranges, imports, and call relationships.
3. **Baseline Test Execution (`sandbox_runner.py`):** Runs `pytest --json-report` to establish the initial pass/fail baseline and tracebacks.
4. **AI Root Cause & Patch Generation (`ai_investigator.py`):** Uses `GeminiProvider` (`google-genai` + `gemini-2.5-flash`) with structured Pydantic JSON outputs to rank root causes, write a failing `test_traceforge_repro_*` test, and propose minimal source edits.
5. **Patch Application & Unified Diff (`patch_engine.py`):** Blocks edits to existing test files, applies patches, and generates unified diffs.
6. **Executable Verification & Self-Healing Retry Loop:** Re-runs `pytest` on the patched workspace. Only marks **VERIFIED** if `failed == 0`, `errors == 0`, and `passed >= baseline.passed`. Retries up to 2 times with failure tracebacks if needed.
7. **Explainable Repair Report:** Displays Before vs. After metrics, runner mode (`docker-isolated` or `subprocess-restricted-fallback`), ranked root causes, unified diffs, reproduction test, and honest known limitations.

---

## Quick Start

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env and set GEMINI_API_KEY=your_actual_key
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3. Optional: Build Docker Sandbox Image
```bash
docker build -t traceforge-runner:latest -f backend/sandbox/Dockerfile.runner backend/sandbox
```
When Docker is unavailable, `RUNNER_MODE=auto` automatically activates `subprocess-restricted-fallback` with secret-stripped environment variables and a 25-second timeout.

---

## Running Tests
```bash
cd backend
pytest tests/test_backend_pipeline.py -v
```
