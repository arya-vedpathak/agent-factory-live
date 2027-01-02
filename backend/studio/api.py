"""HTTP API for the Studio. Mounted by backend/app.py with a single guarded call (see studio.mount)."""
from __future__ import annotations

import os

import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import STUDIO_VERSION, designs, llm, memory, pipeline, runner
from .blueprints import domain_catalog
from .emitters.assemble import ENGINE_DIR
from .env import ensure_env

router = APIRouter(prefix="/api/studio", tags=["studio"])


class Options(BaseModel):
    platform: str = "auto"
    backend: str = "auto"
    domains: list[str] = []
    currency: str = ""
    color: str = ""
    app_name: str = ""
    use_ai: bool = True
    demo_data: bool = True
    design: str = "auto"
    design_ref: dict | None = None
    design_tweaks: dict = {}


class PromptRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    options: Options = Options()
    history_id: str | None = None


class RefineRequest(BaseModel):
    instruction: str = Field(min_length=5, max_length=2000)
    use_ai: bool = True


class FactRequest(BaseModel):
    text: str = Field(min_length=3, max_length=300)
    scope: str = "global"
    history_id: str | None = None


def _safe_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value or ""):
        raise HTTPException(400, "Invalid id")
    return value


@router.get("/health")
def health():
    ensure_env()
    return {"studio": STUDIO_VERSION, "engine_built": (ENGINE_DIR / "engine.iife.js").exists(), "ai": llm.status()}


@router.get("/overview")
def overview_route(request: Request, mine: bool = False):
    """Dashboard numbers for the whole team (default) or only the signed-in member's work (?mine=1)."""
    from . import overview, team
    user = team.user_from_request(request) if mine else None
    return overview.build(user["id"] if user else None)


@router.get("/llm-check")
def llm_check(provider: str | None = None):
    """Makes one tiny live call to the AI engine so you can see whether the key / model / network work. Never returns the key."""
    if provider and provider not in ("unsloth", "groq"):
        raise HTTPException(400, "provider must be unsloth or groq")
    return llm.status(test=True, provider=provider)


class ProviderReq(BaseModel):
    provider: str


class EngineFields(BaseModel):
    base: str | None = None
    key: str | None = None
    model: str | None = None
    clear_key: bool = False


class AISettingsReq(BaseModel):
    unsloth: EngineFields | None = None
    groq: EngineFields | None = None


@router.get("/ai-settings")
def ai_settings_get():
    """Engine addresses/models and whether a key is set. Keys themselves are never returned."""
    return llm.public_settings()


@router.post("/ai-settings")
def ai_settings_save(req: AISettingsReq):
    """Save Unsloth / Groq settings from the Agent Monitoring page (they override the server's environment variables)."""
    try:
        llm.save_settings({k: v.model_dump(exclude_none=True) for k, v in (("unsloth", req.unsloth), ("groq", req.groq)) if v})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"settings": llm.public_settings(), "status": llm.status()}


@router.post("/ai-provider")
def ai_provider(req: ProviderReq):
    """Choose the AI engine for the whole team: auto (Unsloth, else Groq), unsloth or groq."""
    try:
        llm.set_choice(req.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return llm.status()


@router.get("/domains")
def domains():
    return {"domains": domain_catalog(), "currencies": ["INR", "USD", "EUR", "GBP", "AED"],
            "designs": designs.catalog(), "platforms": [{"key": "auto", "label": "Auto-detect"}, {"key": "web", "label": "Web app"}, {"key": "mobile", "label": "Mobile app (PWA)"}, {"key": "desktop", "label": "Desktop app (PWA)"}],
            "backends": [{"key": "auto", "label": "Best fit (auto)"}, {"key": "fastapi", "label": "Python · FastAPI"}, {"key": "express", "label": "Node.js · Express"}]}


@router.post("/analyze")
def analyze(req: PromptRequest):
    return pipeline.analyze(req.prompt, req.options.model_dump(), req.history_id)


@router.post("/preview")
def preview(req: PromptRequest):
    try:
        return pipeline.preview(req.prompt, req.options.model_dump())
    except Exception as exc:
        raise HTTPException(500, f"Preview failed: {exc}") from exc


@router.post("/generate")
def generate(req: PromptRequest):
    try:
        return pipeline.generate(req.prompt, req.options.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Studio build failed: {exc}") from exc


@router.get("/projects")
def projects():
    return {"projects": memory.list_projects()}


@router.get("/projects/{history_id}")
def project(history_id: str):
    p = memory.get_project(_safe_id(history_id))
    if not p:
        raise HTTPException(404, "Studio project not found")
    return p


@router.get("/projects/{history_id}/preview", response_class=HTMLResponse)
def project_preview(history_id: str):
    try:
        return HTMLResponse(pipeline.preview_for_project(_safe_id(history_id)))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/projects/{history_id}/refine")
def refine(history_id: str, req: RefineRequest):
    try:
        return pipeline.refine(_safe_id(history_id), req.instruction, req.use_ai)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Refinement failed: {exc}") from exc


@router.get("/memory")
def get_memory(history_id: str | None = None):
    return {"facts": memory.list_facts(history_id), "preferences": memory.preferences_from_facts(memory.list_facts(history_id)), "projects": memory.list_projects(10)}


@router.post("/memory/facts")
def add_fact(req: FactRequest):
    try:
        return memory.add_fact(req.text, req.scope, req.history_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.delete("/memory/facts/{fact_id}")
def delete_fact(fact_id: int):
    if not memory.delete_fact(fact_id):
        raise HTTPException(404, "Fact not found")
    return {"deleted": True}


# ---------- run & verify what was generated ----------
def _run_call(fn, project_id: str):
    try:
        return fn(_safe_id(project_id))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/runs")
def runs():
    return {"runs": runner.list_runs()}


@router.get("/runs/{project_id}")
def run_status(project_id: str):
    out = _run_call(runner.status, project_id)
    if os.environ.get("VERCEL"):  # live website: the app runs in the browser instead of on a server
        out = {**out, "live": True, "preview_url": f"/api/studio/apps/{_safe_id(project_id)}/preview"}
    return out


@router.get("/apps/{project_id}/preview", response_class=HTMLResponse)
def app_preview(project_id: str):
    """The newest version of a generated app, running fully in the browser with demo data."""
    hid = memory.latest_history_for(_safe_id(project_id))
    if not hid:
        raise HTTPException(404, "Project not found. Generate it first.")
    return HTMLResponse(pipeline.preview_for_project(hid))


@router.post("/runs/{project_id}/start")
def run_start(project_id: str):
    return _run_call(runner.start, project_id)


@router.post("/runs/{project_id}/stop")
def run_stop(project_id: str):
    return _run_call(runner.stop, project_id)


@router.get("/runs/{project_id}/logs")
def run_logs(project_id: str, lines: int = 200):
    return {"logs": runner.logs(_safe_id(project_id), max(10, min(lines, 1000)))}


@router.post("/runs/{project_id}/verify")
def run_verify(project_id: str):
    return _run_call(runner.verify, project_id)
