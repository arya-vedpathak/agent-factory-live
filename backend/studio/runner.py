"""Run what the factory generates, so it can be checked before anyone downloads it.

A project is copied to ~/.agent_factory/runs/<project_id>/ (the original files and the downloadable ZIP stay clean), started on a free
127.0.0.1 port and probed. Three kinds are understood:
  fastapi  - generated Studio apps (python)     express - generated Studio apps (node)     script - classic starter templates
Only the project's own folder is touched. Processes listen on 127.0.0.1 only and are stopped when the factory exits."""
from __future__ import annotations

import atexit
import datetime as _dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
OUTPUTS = BACKEND / __import__("os").environ.get("FACTORY_OUTPUTS", "outputs")
# Work copies live OUTSIDE the backend folder. `uvicorn --reload` watches the backend folder and would restart the factory
# (killing the running app) every time a run copies or writes files there.
RUNS = Path(os.environ.get("AGENT_FACTORY_RUNS") or (Path.home() / ".agent_factory" / "runs"))
PORTS = range(9100, 9200)
ADMIN = {"email": "admin@example.com", "password": "admin123"}
_runs: dict[str, dict] = {}
_lock = threading.Lock()


def _valid(project_id: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,120}", project_id or ""))


def _project_dir(project_id: str) -> Path:
    if not _valid(project_id):
        raise ValueError("Invalid project id")
    d = (OUTPUTS / project_id).resolve()
    if OUTPUTS.resolve() not in d.parents or not d.is_dir():
        raise FileNotFoundError("Project files not found. Generate the project first.")
    return d


def detect_kind(d: Path) -> str:
    if (d / "server.js").exists() and (d / "package.json").exists():
        return "express"
    if (d / "main.py").exists() and (d / "core").is_dir():
        return "fastapi"
    if (d / "main.py").exists():
        return "script"
    raise ValueError("Nothing runnable found in this project (no main.py or server.js).")


def _free_port() -> int:
    used = {r.get("port") for r in _runs.values() if r["status"] in ("installing", "starting", "running")}
    for p in PORTS:
        if p in used:
            continue
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise RuntimeError("No free port between 9100 and 9199. Stop another run first.")


def _log(run: dict, text: str) -> None:
    with open(run["log_path"], "a", encoding="utf-8", errors="replace") as f:
        f.write(text.rstrip("\n") + "\n")


def _copy_sources(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    ignore = shutil.ignore_patterns("node_modules", ".run_venv", "__pycache__", ".git", "*.db", "*.log", ".env", "_runs")
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)
    for stale in dst.glob("*.db"):
        stale.unlink(missing_ok=True)  # every run starts from a clean, seeded database


def _python_has_deps() -> bool:
    code = "import fastapi, uvicorn, sqlalchemy, jwt, httpx, bs4"
    return subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


def _run_checked(run: dict, cmd: list[str], cwd: Path, timeout: int, env: dict | None = None) -> bool:
    _log(run, "$ " + " ".join(cmd))
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        _log(run, f"timed out after {timeout}s")
        return False
    except FileNotFoundError as exc:
        _log(run, f"command not found: {exc}")
        return False
    _log(run, (p.stdout + p.stderr)[-2500:])
    return p.returncode == 0


def _prepare_python(run: dict, work: Path) -> str | None:
    if _python_has_deps():
        return sys.executable
    venv = work / ".run_venv"
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        if not _run_checked(run, [sys.executable, "-m", "venv", str(venv)], work, 180):
            return None
    skip = ("psycopg2", "pytest")  # httpx is needed at runtime by core/scraper.py
    reqs = [ln for ln in (work / "requirements.txt").read_text().splitlines() if ln.strip() and not any(s in ln for s in skip)]
    (work / ".run_requirements.txt").write_text("\n".join(reqs) + "\n")
    run["status"] = "installing"
    if not _run_checked(run, [str(py), "-m", "pip", "install", "-q", "-r", ".run_requirements.txt"], work, 600):
        return None
    return str(py)


def _wait_http(url: str, seconds: int, proc: subprocess.Popen) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def _launch(project_id: str, run: dict, src: Path) -> None:
    try:
        kind = run["kind"]
        work = RUNS / project_id
        _copy_sources(src, work)
        run["status"] = "installing" if kind != "script" else "starting"
        env = {**os.environ, "PORT": str(run["port"]), "HOST": "127.0.0.1", "ADMIN_EMAIL": ADMIN["email"], "ADMIN_PASSWORD": ADMIN["password"],
               "SEED_DEMO_DATA": "true", "CORS_ORIGINS": "*", "AUTH_REQUIRED": "true", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for k in ("UNSLOTH_API_KEY", "TEAM_SECRET"):
            env.pop(k, None)  # a generated app never needs the factory's secrets
        if kind == "script":
            _log(run, "$ python main.py")
            p = subprocess.run([sys.executable, "main.py"], cwd=work, capture_output=True, text=True, timeout=30, env=env)
            _log(run, p.stdout + p.stderr)
            run.update(status="finished" if p.returncode == 0 else "failed", output=(p.stdout + p.stderr).strip(), error=None if p.returncode == 0 else "The script exited with an error. See logs.")
            return
        if kind == "fastapi":
            py = _prepare_python(run, work)
            if not py:
                run.update(status="failed", error="Could not install the Python packages. See logs.")
                return
            cmd = [py, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(run["port"])]
        else:
            node, npm = shutil.which("node"), shutil.which("npm")
            if node is None or npm is None:
                run.update(status="failed", error="Node.js is not installed on the machine running the factory. Install Node 18+ or choose the Python backend.")
                return
            if not (work / "node_modules").is_dir() and not _run_checked(run, [npm, "install", "--no-audit", "--no-fund", "--loglevel=error"], work, 900, env):
                run.update(status="failed", error="npm install failed. See logs.")
                return
            cmd = [node, "server.js"]
        run["status"] = "starting"
        _log(run, "$ " + " ".join(cmd))
        logf = open(run["log_path"], "a", encoding="utf-8", errors="replace")
        flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdout=logf, stderr=subprocess.STDOUT, **flags)
        run["proc"] = proc
        if _wait_http(f"http://127.0.0.1:{run['port']}/api/health", 90, proc):
            run.update(status="running", started_at=_dt.datetime.now().isoformat(timespec="seconds"))
        else:
            code = proc.poll()
            run.update(status="failed", error="The app stopped while starting. See logs." if code is not None else "The app did not answer within 90 seconds. See logs.")
            _terminate(run)
    except Exception as exc:  # never leave a run stuck in 'installing'
        run.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        _log(run, f"launcher error: {exc}")


def _terminate(run: dict) -> None:
    proc = run.get("proc")
    if not proc or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=8)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _public(run: dict | None, project_id: str) -> dict:
    if not run:
        return {"project_id": project_id, "status": "stopped", "runnable": True}
    proc = run.get("proc")
    if run["status"] == "running" and proc is not None and proc.poll() is not None:
        run.update(status="failed", error="The app stopped unexpectedly. See logs.")
    url = f"http://localhost:{run['port']}" if run.get("port") and run["kind"] != "script" else None
    return {"project_id": project_id, "status": run["status"], "kind": run["kind"], "port": run.get("port"), "url": url, "error": run.get("error"),
            "started_at": run.get("started_at"), "login": ADMIN if run["kind"] != "script" else None, "output": run.get("output"), "runnable": True}


# ---------- public API ----------
def start(project_id: str) -> dict:
    if os.environ.get("VERCEL"):  # serverless: no background processes or open ports
        raise RuntimeError("Run is not available on the live website (it has no server to start apps on). "
                           "Download the ZIP and run it on your laptop, or use the factory locally with start-backend.bat.")
    src = _project_dir(project_id)
    kind = detect_kind(src)
    with _lock:
        cur = _runs.get(project_id)
        if cur and cur["status"] in ("installing", "starting", "running"):
            return _public(cur, project_id)
        RUNS.mkdir(parents=True, exist_ok=True)
        log_path = RUNS / f"{project_id}.log"
        log_path.write_text("", encoding="utf-8")
        run = {"kind": kind, "status": "installing", "port": _free_port() if kind != "script" else None, "log_path": log_path, "proc": None, "error": None}
        _runs[project_id] = run
    threading.Thread(target=_launch, args=(project_id, run, src), daemon=True).start()
    return _public(run, project_id)


def stop(project_id: str) -> dict:
    run = _runs.get(project_id)
    if run:
        _terminate(run)
        run.update(status="stopped", error=None)
    return _public(run, project_id)


def status(project_id: str) -> dict:
    if not _valid(project_id):
        raise ValueError("Invalid project id")
    return _public(_runs.get(project_id), project_id)


def logs(project_id: str, lines: int = 200) -> str:
    run = _runs.get(project_id)
    if not run:
        return ""
    try:
        return "\n".join(Path(run["log_path"]).read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def list_runs() -> list[dict]:
    return [_public(r, pid) for pid, r in _runs.items()]


def _http(method: str, url: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw[:1] in "{[" else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()[:300]
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw
    except Exception as exc:
        return 0, str(exc)


def _sample(field: dict, options: dict):
    t = field["type"]
    if t == "ref":
        ids = options.get(field.get("ref")) or []
        return ids[0] if ids else None
    if t == "enum":
        return (field.get("options") or [""])[0]
    if t in ("int",):
        return 1
    if t in ("float", "money", "percent", "number"):
        return 10
    if t == "bool":
        return True
    if t == "email":
        return "verify@example.com"
    if t == "url":
        return "https://example.com"
    if t == "date":
        return _dt.date.today().isoformat()
    if t == "datetime":
        return _dt.datetime.now().isoformat(timespec="minutes")
    if t == "phone":
        return "+911234567890"
    return "Verification check"


def verify(project_id: str) -> dict:
    """Probe the running app: health, login, every module's list, dashboard, and one create/read/delete round trip."""
    run = _runs.get(project_id)
    if not run or run["status"] != "running" or run["kind"] == "script":
        raise ValueError("Start the project first, then verify.")
    base = f"http://127.0.0.1:{run['port']}"
    checks: list[dict] = []

    def add(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:200]})
        return ok

    code, body = _http("GET", base + "/api/health")
    add("App is up (/api/health)", code == 200, f"HTTP {code}")
    code, body = _http("POST", base + "/api/auth/login", None, ADMIN)
    token = body.get("token") if isinstance(body, dict) else None
    add("Admin login works", code == 200 and token, f"HTTP {code}")
    code, meta = _http("GET", base + "/api/meta")
    ents = (meta.get("entities") if isinstance(meta, dict) else None) or []
    add("Blueprint served (/api/meta)", code == 200 and ents, f"{len(ents)} modules")
    code, _ = _http("GET", base + "/")
    add("Web UI is served (/)", code == 200, f"HTTP {code}")
    if token:
        counts = {}
        for e in ents:
            code, data = _http("GET", f"{base}/api/{e['key']}?page_size=1", token)
            total = data.get("total") if isinstance(data, dict) else (len(data) if isinstance(data, list) else None)
            counts[e["key"]] = total
            add(f"List {e['label']}", code == 200, f"HTTP {code}, {total} rows")
        code, _ = _http("GET", base + "/api/dashboard", token)
        add("Dashboard numbers", code == 200, f"HTTP {code}")
        options = {}
        for e in ents:
            code, data = _http("GET", f"{base}/api/{e['key']}?page_size=1", token)
            items = (data.get("items") or data.get("rows") or data.get("data") or []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            options[e["key"]] = [r["id"] for r in items if isinstance(r, dict) and "id" in r]
        for e in ents:  # first module we can fill in with plain values
            fields = [f for f in e["fields"] if not f.get("formula") and not f.get("rollup") and f["name"] != "id"]
            payload, ok = {}, True
            for f in fields:
                if f.get("required") or f["type"] == "ref" and f.get("required"):
                    v = _sample(f, options)
                    if v is None:
                        ok = False
                        break
                    payload[f["name"]] = v
            if not ok or not payload:
                continue
            for f in fields:
                if f.get("unique") and f["name"] in payload and isinstance(payload[f["name"]], str):
                    payload[f["name"]] = f"VERIFY-{int(time.time())}"
            code, made = _http("POST", f"{base}/api/{e['key']}", token, payload)
            rid = made.get("id") if isinstance(made, dict) else None
            add(f"Create a record in {e['label']}", code == 201 and rid, f"HTTP {code}" + ("" if rid else f" {str(made)[:120]}"))
            if rid:
                code, _ = _http("GET", f"{base}/api/{e['key']}/{rid}", token)
                add("Read it back", code == 200, f"HTTP {code}")
                code, _ = _http("DELETE", f"{base}/api/{e['key']}/{rid}", token)
                add("Delete it again", code == 200, f"HTTP {code}")
            break
    passed = sum(1 for c in checks if c["ok"])
    return {"project_id": project_id, "passed": passed, "total": len(checks), "ok": passed == len(checks), "checks": checks}


def stop_all() -> None:
    for run in list(_runs.values()):
        try:
            _terminate(run)
        except Exception:
            pass


atexit.register(stop_all)
