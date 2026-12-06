```text
████████╗██████╗  █████╗  ██████╗███████╗███████╗ ██████╗ ██████╗  ██████╗ ███████╗
╚══██╔══╝██╔══██╗██╔══██╗██╔════╝██╔════╝██╔════╝██╔═══██╗██╔══██╗██╔════╝ ██╔════╝
   ██║   ██████╔╝███████║██║     █████╗  █████╗  ██║   ██║██████╔╝██║  ███╗█████╗  
   ██║   ██╔══██╗██╔══██║██║     ██╔══╝  ██╔══╝  ██║   ██║██╔══██╗██║   ██║██╔══╝  
   ██║   ██║  ██║██║  ██║╚██████╗███████╗██║     ╚██████╔╝██║  ██║╚██████╔╝███████╗
   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚══════╝╚═╝      ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚══════╝
```

<p align="center"><strong>Don't just hand over the fix. Guide developers to discover and prove it themselves.</strong></p>

## Quick Links & Live Demo

- **Demo Video (Google Drive):** https://drive.google.com/file/d/1g5VQM3QtDSbwkK6-nkRSF_H2r9ereYEh/view?usp=drivesdk
- **GitHub Repository:** https://github.com/Siddhartha-naidu/TraceForce-AI
- **Live Web App (Vercel):** [trace-force-ai.vercel.app](https://trace-force-ai.vercel.app)
- **Backend API Health (Render):** [traceforce-ai.onrender.com/api/health](https://traceforce-ai.onrender.com/api/health)

---

**TraceForge AI** is a **Socratic Guided Debugging & Learning Platform** with executable sandbox verification. Instead of handing over auto-generated patches, TraceForge AI diagnoses bugs using Python AST intelligence, generates a failing `pytest` reproduction test, asks targeted Socratic questions and 3-tier progressive hints, and lets developers write and verify their own fix in an isolated sandbox.

---

## Guided Debugging Workflow

1. **Workspace Ingestion (`repo_loader.py`):** Loads the built-in Demo Repo (4-Bug Suite or Infinite Loop Bug), clones a public GitHub repo, or extracts an uploaded ZIP (with Zip-Slip & symlink protection).
2. **AST Codebase Intelligence (`ast_mapper.py`):** Parses Python files with `ast` to extract symbols, line ranges, imports, and call edges.
3. **Baseline Test Execution (`sandbox_runner.py`):** Runs `pytest --json-report` in `docker-isolated` or `subprocess-restricted-fallback` mode to capture the initial pass/fail baseline.
4. **Socratic Diagnosis & Hints (`ai_investigator.py`):** Uses `GeminiProvider` (`gemini-3.5-flash-lite` primary with fast `0.25s` backoff & automatic model failover) to produce:
   - Conceptual issue explanation & suspected code regions,
   - 3–5 Socratic diagnostic questions,
   - 3-tier progressive hints (unlocked one level at a time, never leaking the exact code),
   - A standalone `test_traceforge_repro_*` pytest reproduction test.
5. **Interactive User Fix & Sandbox Verification (`/api/verify-user-fix`):** Developers edit the target files directly in the dark-mode workbench (with an optional Socratic **Ask Mentor** chat), then run the sandbox to verify zero regressions and inspect unified diffs of their own changes.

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
npm run dev:turbo  # or: npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## Running Tests
```bash
cd backend
pytest tests/test_backend_pipeline.py -v
```
