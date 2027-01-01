"""Application entry point:  uvicorn main:app --reload"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from core import auth, config, crud, dashboard, events, scraper
from core.database import migrate
from core.registry import BP, ENT
from core.seed import seed_if_empty


@asynccontextmanager
async def lifespan(_app):
    migrate()
    auth.ensure_admin()
    if config.SEED_DEMO_DATA and seed_if_empty():
        print("Loaded demo data. Set SEED_DEMO_DATA=false to start empty.")
    yield


app = FastAPI(title=BP["name"], lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(crud.HttpError)
async def _http_error(_r, exc: crud.HttpError):
    body = {"detail": exc.detail}
    if exc.errors:
        body["errors"] = exc.errors
    return JSONResponse(body, status_code=exc.status)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": BP["name"], "auth_required": config.AUTH_REQUIRED}


@app.get("/api/meta")
def meta():
    return BP


app.include_router(auth.router)
from fastapi import APIRouter  # noqa: E402

router = APIRouter(prefix="/api", dependencies=[Depends(auth.require_user)])


@router.get("/events")
async def sse(request: Request):
    return StreamingResponse(events.stream(request), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/dashboard")
def dash():
    return dashboard.build()


# ---- web scraper module (see core/scraper.py) ----
@router.post("/scraper/run")
async def scrape_run(request: Request, user=Depends(auth.require_user)):
    import anyio
    body = await _json(request)
    return await anyio.to_thread.run_sync(scraper.run, body, (user or {}).get("email"))


@router.get("/scraper/jobs")
def scrape_jobs(limit: int = 50):
    return scraper.list_jobs(limit)


@router.get("/scraper/jobs/{jid}")
def scrape_job(jid: int):
    return scraper.get_job(jid)


@router.delete("/scraper/jobs/{jid}")
def scrape_delete(jid: int):
    return scraper.delete_job(jid)


def _register(key: str):
    @router.get(f"/{key}", name=f"list_{key}")
    def _list(request: Request):
        return crud.list_rows(key, dict(request.query_params))

    @router.get(f"/{key}/options", name=f"options_{key}")
    def _options():
        return crud.options(key)

    @router.get(f"/{key}/{{rid}}", name=f"get_{key}")
    def _get(rid: int):
        return crud.get_row(key, rid)

    @router.post(f"/{key}", status_code=201, name=f"create_{key}")
    async def _create(request: Request):
        return crud.create_row(key, await _json(request))

    @router.put(f"/{key}/{{rid}}", name=f"update_{key}")
    async def _update(rid: int, request: Request):
        return crud.update_row(key, rid, await _json(request))

    @router.delete(f"/{key}/{{rid}}", name=f"delete_{key}")
    def _delete(rid: int):
        return crud.delete_row(key, rid)


async def _json(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise crud.HttpError(400, "Invalid JSON")
    if not isinstance(body, dict):
        raise crud.HttpError(400, "Expected a JSON object")
    return body


for _key in ENT:
    _register(_key)
app.include_router(router)


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def _api_404(rest: str):
    return JSONResponse({"detail": "Not found"}, status_code=404)


_static = Path(__file__).parent / "static"
if _static.exists():
    app.mount("/assets", StaticFiles(directory=_static / "assets"), name="assets") if (_static / "assets").exists() else None

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (_static / path).resolve()
        if path and f.is_file() and _static in f.parents:
            return FileResponse(f)
        return FileResponse(_static / "index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=config.PORT)
