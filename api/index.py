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



class FreshPageMiddleware:
    """The page itself (index.html) must never come from the browser's cache: on Vercel every build's copy
    has the same date and size, so the browser was told "not modified" and kept showing an old version.
    Assets under /assets/ have a content hash in their name, so they can be cached normally."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "") if scope["type"] == "http" else ""
        last = path.rsplit("/", 1)[-1]
        is_page = scope["type"] == "http" and not path.startswith(("/api/", "/assets/")) and (last == "" or last.endswith(".html") or "." not in last)
        if not is_page:
            return await self.app(scope, receive, send)
        scope = dict(scope, headers=[(k, v) for k, v in scope["headers"] if k not in (b"if-none-match", b"if-modified-since")])

        async def send_fresh(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() not in (b"etag", b"last-modified", b"cache-control")]
                headers.append((b"cache-control", b"no-store, max-age=0"))
                message = dict(message, headers=headers)
            await send(message)

        await self.app(scope, receive, send_fresh)


app = FreshPageMiddleware(persist.PersistMiddleware(fastapi_app))
