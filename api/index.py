"""Vercel entry point for the Agent Factory API.

Vercel's file system is read-only except /tmp, so the factory works in /tmp and persist.py
saves that folder to Vercel Blob after every change (and loads it on start), so accounts and
projects survive server restarts.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("FACTORY_OUTPUTS", "/tmp/agent_factory_outputs")
os.environ.setdefault("AGENT_FACTORY_RUNS", "/tmp/agent_factory_runs")
Path(os.environ["FACTORY_OUTPUTS"]).mkdir(parents=True, exist_ok=True)

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import persist  # noqa: E402

persist.pull(force=True)  # restore saved accounts/projects before the app opens its database

from app import app as fastapi_app  # noqa: E402  (FastAPI app with all /api routes)
app = fastapi_app

# The built web UI (frontend/ -> backend/web) is served by the same app, so the site and its API share one URL.
from fastapi.staticfiles import StaticFiles  # noqa: E402

WEB = BACKEND / "web"
if WEB.is_dir():
    fastapi_app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")

app = persist.PersistMiddleware(fastapi_app)
