"""Keeps the factory's data (accounts, history, generated projects) in Vercel Blob.

Vercel wipes /tmp whenever a server instance stops, so the whole outputs folder is saved as one
private blob (state.tar.gz) after every change and loaded again when an instance starts or another
instance has saved something newer. Without BLOB_READ_WRITE_TOKEN (local use) this does nothing.
"""
from __future__ import annotations

import io
import os
import shutil
import tarfile
import threading
import time
from pathlib import Path

STATE = "agent-factory/state.tar.gz"
SKIP = {"_archives", "_edit_backups"}  # rebuilt on demand, no need to store
CHECK_EVERY = 4.0  # seconds between "is there a newer save?" checks

_lock = threading.RLock()
_etag: str | None = None
_checked = 0.0


def enabled() -> bool:
    return bool(os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip())


def _out() -> Path:
    return Path(os.environ.get("FACTORY_OUTPUTS") or Path(__file__).resolve().parent / "outputs")


def _blob():
    import vercel.blob.sync as blob  # imported lazily: only needed on Vercel
    return blob


def pull(force: bool = False) -> None:
    """Load the latest saved state if it is newer than what this instance has."""
    global _etag, _checked
    if not enabled():
        return
    with _lock:
        now = time.time()
        if not force and now - _checked < CHECK_EVERY:
            return
        _checked = now
        blob = _blob()
        try:
            head = blob.head_blob(STATE)
        except blob.BlobNotFoundError:
            return
        except Exception as e:  # storage hiccup: keep serving from local data
            print("persist: head failed:", e)
            return
        if head.etag == _etag:
            return
        try:
            data = blob.get_blob(STATE, access="private").body
            if hasattr(data, "read"):
                data = data.read()
            out = _out()
            tmp = out.with_name(out.name + ".incoming")
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            with tarfile.open(fileobj=io.BytesIO(bytes(data)), mode="r:gz") as tar:
                tar.extractall(tmp, filter="data")
            shutil.rmtree(out, ignore_errors=True)
            tmp.rename(out)
            _etag = head.etag
        except Exception as e:
            print("persist: load failed:", e)


def push() -> None:
    """Save the outputs folder (database + generated projects)."""
    global _etag, _checked
    if not enabled():
        return
    with _lock:
        out = _out()
        if not out.is_dir():
            return
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for item in sorted(out.iterdir()):
                if item.name in SKIP or item.name.endswith("-journal"):
                    continue
                tar.add(item, arcname=item.name)
        try:
            res = _blob().put_blob(STATE, buf.getvalue(), access="private", allow_overwrite=True,
                                   content_type="application/gzip")
            _etag, _checked = res.etag, time.time()
        except Exception as e:
            print("persist: save failed:", e)


_alock = None


def _change_lock():
    global _alock
    import asyncio
    if _alock is None:
        _alock = asyncio.Lock()
    return _alock


class PersistMiddleware:
    """ASGI wrapper: refresh state before API calls, save it after successful changes."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not enabled() or not scope.get("path", "").startswith("/api/"):
            return await self.app(scope, receive, send)
        import anyio
        if scope.get("method", "GET") in ("GET", "HEAD", "OPTIONS"):
            await anyio.to_thread.run_sync(pull)
            return await self.app(scope, receive, send)
        # A change: work on the newest saved state, one change at a time on this server, so two quick
        # changes (or two servers) don't overwrite each other's data with an older copy.
        async with _change_lock():
            await anyio.to_thread.run_sync(lambda: pull(force=True))
            await self._change(scope, receive, send)

    async def _change(self, scope, receive, send):
        import anyio
        # A change: hold the answer until the new state is saved, so a serverless freeze can't lose it.
        held, status = [], {"code": 500}

        async def hold(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            held.append(message)

        await self.app(scope, receive, hold)
        if status["code"] < 400:
            await anyio.to_thread.run_sync(push)
        for message in held:
            await send(message)
