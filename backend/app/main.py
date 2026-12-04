"""FastAPI application entrypoint for TraceForge AI."""

import asyncio
import json
import logging
import queue
import threading
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.models.schemas import InvestigationReport, StageEvent
from app.services.llm_provider import GeminiProvider, LLMProviderError
from app.services.patch_engine import run_verified_repair_pipeline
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
    description="Autonomous Bug Investigation & Verified Code Repair Platform",
    version="1.0.0",
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    """Return backend health, sandbox runner capability, and API key status (boolean only)."""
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
):
    workspace = create_isolated_workspace()
    try:
        if source_type == "demo":
            load_demo_repo(workspace)
        elif source_type == "github":
            if not github_url:
                raise RepoLoadError("github_url is required when source_type='github'.")
            load_github_repo(github_url, workspace)
        elif source_type == "zip":
            if not zip_bytes:
                raise RepoLoadError("zip_file is required when source_type='zip'.")
            extract_zip_safe(zip_bytes, workspace)
        else:
            raise RepoLoadError(f"Unsupported source_type: {source_type}")
        return workspace
    except Exception:
        cleanup_workspace(workspace)
        raise


@app.post("/api/investigate", response_model=InvestigationReport)
async def investigate_endpoint(
    source_type: str = Form(...),
    bug_report: str = Form(...),
    github_url: Optional[str] = Form(None),
    zip_file: Optional[UploadFile] = File(None),
):
    """Run the 7-stage verified code repair pipeline and return the full report."""
    if not bug_report.strip():
        raise HTTPException(status_code=400, detail="bug_report cannot be empty.")

    zip_bytes = await zip_file.read() if zip_file is not None else None
    cfg = get_settings()

    try:
        provider = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    except LLMProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    try:
        workspace = _ingest_workspace(source_type, github_url, zip_bytes)
    except RepoLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        report = await asyncio.to_thread(
            run_verified_repair_pipeline,
            workspace,
            bug_report,
            provider,
            cfg,
        )
        return report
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
    """Stream real-time 7-stage progress events (SSE) followed by the final InvestigationReport."""
    if not bug_report.strip():
        raise HTTPException(status_code=400, detail="bug_report cannot be empty.")

    zip_bytes = await zip_file.read() if zip_file is not None else None
    cfg = get_settings()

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
            workspace = _ingest_workspace(source_type, github_url, zip_bytes)
            report = run_verified_repair_pipeline(
                workspace=workspace,
                bug_report=bug_report,
                provider=provider,
                settings=cfg,
                on_stage=lambda ev: event_queue.put(
                    {"type": "stage", "data": ev.model_dump()}
                ),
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
