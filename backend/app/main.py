"""FastAPI application entrypoint for TraceForge AI Socratic Debugging Platform."""

import asyncio
import json
import logging
import queue
import shutil
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.models.schemas import (
    GuidedInvestigationReport,
    MentorChatRequest,
    MentorChatResponse,
    StageEvent,
    VerifyUserFixRequest,
    VerifyUserFixResponse,
)
from app.services.ai_investigator import answer_mentor_question
from app.services.llm_provider import GeminiProvider, LLMProviderError
from app.services.patch_engine import (
    PatchApplicationError,
    run_guided_investigation_pipeline,
    verify_user_fix_in_sandbox,
)
from app.services.repo_loader import (
    RepoLoadError,
    cleanup_workspace,
    create_isolated_workspace,
    extract_zip_safe,
    load_demo_repo,
    load_github_repo,
)
from app.services.sandbox_runner import is_docker_available, resolve_runner_mode

logger = logging.getLogger("traceforge.api")

_resolved_model_cache: dict[tuple[str, str], str] = {}
_ZIP_SESSION_ROOT = Path(tempfile.gettempdir()) / "traceforge_zip_sessions"


def _resolve_active_model(api_key: str, configured_model: str) -> str:
    cleaned = (api_key or "").strip().strip('"').strip("'")
    if not cleaned or cleaned == "your_gemini_api_key_here":
        return configured_model
    cache_key = (cleaned[-6:], configured_model)
    if cache_key not in _resolved_model_cache:
        try:
            provider = GeminiProvider(
                api_key=cleaned, model=configured_model, discover_models=True
            )
            _resolved_model_cache[cache_key] = provider.active_model
        except Exception:
            _resolved_model_cache[cache_key] = configured_model
    return _resolved_model_cache[cache_key]


app = FastAPI(
    title="TraceForge AI",
    description="Socratic Guided Debugging & Verified Code Repair Platform",
    version="2.0.0",
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    """Return backend health, sandbox runner capability, and active resolved model."""
    cfg = get_settings()
    try:
        active_runner = resolve_runner_mode(cfg)
    except RuntimeError:
        active_runner = "subprocess-restricted-fallback"

    cleaned_key = (cfg.gemini_api_key or "").strip().strip('"').strip("'")
    gemini_configured = bool(
        cleaned_key and cleaned_key != "your_gemini_api_key_here"
    )
    active_model = _resolve_active_model(cleaned_key, cfg.gemini_model)

    return {
        "status": "ok",
        "docker_available": is_docker_available(),
        "active_runner_mode": active_runner,
        "gemini_configured": gemini_configured,
        "model": active_model,
    }


def _ingest_workspace(
    source_type: str,
    github_url: Optional[str],
    zip_bytes: Optional[bytes],
    investigation_id: Optional[str] = None,
) -> Path:
    workspace = create_isolated_workspace()
    try:
        if source_type == "demo":
            load_demo_repo(workspace)
        elif source_type == "github":
            if not github_url:
                raise RepoLoadError("github_url is required when source_type='github'.")
            load_github_repo(github_url, workspace)
        elif source_type == "zip":
            if zip_bytes:
                extract_zip_safe(zip_bytes, workspace)
                if investigation_id:
                    _ZIP_SESSION_ROOT.mkdir(parents=True, exist_ok=True)
                    snap = _ZIP_SESSION_ROOT / investigation_id
                    if snap.exists():
                        shutil.rmtree(snap, ignore_errors=True)
                    shutil.copytree(workspace, snap)
            elif investigation_id and (_ZIP_SESSION_ROOT / investigation_id).exists():
                shutil.copytree(
                    _ZIP_SESSION_ROOT / investigation_id,
                    workspace,
                    dirs_exist_ok=True,
                )
            else:
                raise RepoLoadError("zip_file is required when source_type='zip'.")
        else:
            raise RepoLoadError(f"Unsupported source_type: {source_type}")
        return workspace
    except Exception:
        cleanup_workspace(workspace)
        raise


@app.post("/api/investigate", response_model=GuidedInvestigationReport)
async def investigate_endpoint(
    source_type: str = Form(...),
    bug_report: str = Form(...),
    github_url: Optional[str] = Form(None),
    zip_file: Optional[UploadFile] = File(None),
):
    """Run Socratic guided investigation (AST + baseline pytest + hints + repro test)."""
    if not bug_report.strip():
        raise HTTPException(status_code=400, detail="bug_report cannot be empty.")

    zip_bytes = await zip_file.read() if zip_file is not None else None
    cfg = get_settings()
    inv_id = f"tf-{uuid.uuid4().hex[:10]}"

    try:
        provider = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    except LLMProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    try:
        workspace = _ingest_workspace(
            source_type, github_url, zip_bytes, investigation_id=inv_id
        )
    except RepoLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        return await asyncio.to_thread(
            run_guided_investigation_pipeline,
            workspace,
            bug_report,
            provider,
            cfg,
            None,
            inv_id,
        )
    except LLMProviderError as exc:
        logger.error("Investigation LLM error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        cleanup_workspace(workspace)


@app.post("/api/investigate/stream")
async def investigate_stream_endpoint(
    source_type: str = Form(...),
    bug_report: str = Form(...),
    github_url: Optional[str] = Form(None),
    zip_file: Optional[UploadFile] = File(None),
):
    """Stream real-time Socratic investigation stages (SSE) + GuidedInvestigationReport."""
    if not bug_report.strip():
        raise HTTPException(status_code=400, detail="bug_report cannot be empty.")

    zip_bytes = await zip_file.read() if zip_file is not None else None
    cfg = get_settings()
    inv_id = f"tf-{uuid.uuid4().hex[:10]}"

    try:
        provider = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    except LLMProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    event_queue: queue.Queue = queue.Queue()

    def worker() -> None:
        workspace = None
        try:
            event_queue.put(
                {
                    "type": "stage",
                    "data": StageEvent(
                        stage=1,
                        name="Workspace Ingestion",
                        status="running",
                        detail=f"Loading {source_type} repository into isolated workspace...",
                    ).model_dump(),
                }
            )
            workspace = _ingest_workspace(
                source_type, github_url, zip_bytes, investigation_id=inv_id
            )
            report = run_guided_investigation_pipeline(
                workspace=workspace,
                bug_report=bug_report,
                provider=provider,
                settings=cfg,
                on_stage=lambda ev: event_queue.put(
                    {"type": "stage", "data": ev.model_dump()}
                ),
                investigation_id=inv_id,
            )
            event_queue.put({"type": "report", "data": report.model_dump()})
        except Exception as exc:
            logger.exception("Streaming investigation failed: %s", exc)
            event_queue.put({"type": "error", "data": {"detail": str(exc)}})
        finally:
            if workspace is not None:
                cleanup_workspace(workspace)
            event_queue.put(None)

    threading.Thread(target=worker, daemon=True).start()

    async def event_generator():
        while True:
            item = await asyncio.to_thread(event_queue.get)
            if item is None:
                break
            yield f"data: {json.dumps(item)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/api/verify-user-fix", response_model=VerifyUserFixResponse)
async def verify_user_fix_endpoint(req: VerifyUserFixRequest):
    """Apply the developer's own edited code to an isolated sandbox and verify with pytest."""
    cfg = get_settings()
    provider: Optional[GeminiProvider] = None
    try:
        provider = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    except LLMProviderError:
        provider = None

    try:
        workspace = _ingest_workspace(
            req.source_type,
            req.github_url,
            None,
            investigation_id=req.investigation_id,
        )
    except RepoLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        return await asyncio.to_thread(
            verify_user_fix_in_sandbox,
            req.investigation_id,
            workspace,
            req.edited_files,
            req.reproduction_test_filename,
            req.reproduction_test_code,
            cfg,
            provider,
            req.baseline_tests,
        )
    except PatchApplicationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        cleanup_workspace(workspace)


@app.post("/api/mentor-chat", response_model=MentorChatResponse)
async def mentor_chat_endpoint(req: MentorChatRequest):
    """Answer a developer's follow-up debugging question in Socratic style."""
    if not req.user_question.strip():
        raise HTTPException(status_code=400, detail="user_question cannot be empty.")

    cfg = get_settings()
    try:
        provider = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    except LLMProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    try:
        guidance = await asyncio.to_thread(
            answer_mentor_question,
            provider,
            req.bug_report,
            req.issue_explanation,
            req.user_question,
            req.current_code_context,
        )
        return MentorChatResponse(guidance=guidance)
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
