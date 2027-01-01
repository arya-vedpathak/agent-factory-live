"""Vercel entry point for the Agent Factory API.

Vercel's file system is read-only except /tmp, so the factory keeps its database,
generated projects and run folders under /tmp (they reset when the server restarts).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("FACTORY_OUTPUTS", "/tmp/agent_factory_outputs")
os.environ.setdefault("AGENT_FACTORY_RUNS", "/tmp/agent_factory_runs")
Path(os.environ["FACTORY_OUTPUTS"]).mkdir(parents=True, exist_ok=True)

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app import app  # noqa: E402  (FastAPI app with all /api routes)

# The built web UI (frontend/ -> backend/web) is served by the same app, so the site and its API share one URL.
from fastapi.staticfiles import StaticFiles  # noqa: E402

WEB = BACKEND / "web"
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")
