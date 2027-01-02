"""Team workspace: every member creates an account, everyone sees every member's projects and activity.

- Accounts live in outputs/context_memory.db (same database as History / Memory), passwords are PBKDF2-hashed.
- Sessions are signed tokens (HMAC-SHA256, 7 days). The token is accepted as `Authorization: Bearer <token>` or `?token=<token>`
  (the second form is for iframes and file downloads that cannot send headers).
- A middleware protects every /api/* route except health, signup and login, and records WHO did WHAT
  (generated / refined / edited / ran / downloaded / deleted) in team_activity - without touching the original endpoints.
- TEAM_AUTH=off in the environment disables the login requirement (used by the automated tests and for solo local use).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware

DB_PATH = Path(__file__).resolve().parents[1] / __import__("os").environ.get("FACTORY_OUTPUTS", "outputs") / "context_memory.db"
SECRET_FILE = DB_PATH.parent / ".team_secret"
TOKEN_DAYS = 7
PUBLIC = ("/api/health", "/api/team/signup", "/api/team/login", "/docs", "/openapi.json", "/redoc")
router = APIRouter(prefix="/api/team", tags=["team"])
_fails: dict[str, list[float]] = {}


def auth_enabled() -> bool:
    return os.environ.get("TEAM_AUTH", "on").strip().lower() not in ("off", "0", "false", "no")


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS team_users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL, last_login TEXT);
    CREATE TABLE IF NOT EXISTS team_activity (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, user_name TEXT, action TEXT NOT NULL, project_id TEXT, history_id TEXT, project_name TEXT, detail TEXT, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS team_owner (project_id TEXT PRIMARY KEY, history_id TEXT, user_id INTEGER, user_name TEXT, created_at TEXT);
    -- The project tables are read here too. On a brand-new database nobody has generated anything yet, so create them (same shape as studio/memory.py).
    CREATE TABLE IF NOT EXISTS project_memory (id TEXT PRIMARY KEY, project_name TEXT NOT NULL, prompt TEXT NOT NULL, requirements TEXT, plan TEXT, outcome TEXT, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS studio_projects (history_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, name TEXT, prompt TEXT, domains TEXT, platform TEXT,
        blueprint TEXT, decision TEXT, options TEXT, version INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT);
    """)
    _seed_demo(c)
    return c


_demo_done = False


def _seed_demo(c) -> None:
    """A shared demo login that exists on every server start (TEAM_DEMO_EMAIL / TEAM_DEMO_PASSWORD, empty email = none)."""
    global _demo_done
    if _demo_done:
        return
    email = os.environ.get("TEAM_DEMO_EMAIL", "demo@parivestra.com").strip().lower()
    password = os.environ.get("TEAM_DEMO_PASSWORD", "Demo@12345")
    if email and password and not c.execute("SELECT 1 FROM team_users WHERE email=?", (email,)).fetchone():
        c.execute("INSERT INTO team_users (name, email, password_hash, created_at) VALUES (?,?,?,?)",
                  ("Demo User", email, hash_password(password), datetime.now(timezone.utc).isoformat(timespec="seconds")))
        c.commit()
    _demo_done = True


def _now() -> str:
    # UTC with an explicit offset, so every teammate's browser shows the right local time wherever the server runs.
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- passwords and tokens ----------
def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)).split("$")[2], digest)
    except Exception:
        return False


def _secret() -> bytes:
    env = os.environ.get("TEAM_SECRET", "").strip()
    if env:
        return env.encode()
    try:
        if SECRET_FILE.exists():
            return SECRET_FILE.read_text().strip().encode()
        SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        value = secrets.token_hex(32)
        SECRET_FILE.write_text(value)
        return value.encode()
    except OSError:
        return b"dev-only-team-secret"


def make_token(user_id: int, name: str = "", email: str = "") -> str:
    claims = {"uid": user_id, "exp": int(time.time()) + TOKEN_DAYS * 86400}
    if email:
        claims.update(name=name, email=email)
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def read_claims(token: str) -> dict | None:
    try:
        payload, sig = token.split(".", 1)
        if not hmac.compare_digest(hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest(), sig):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return data if data["exp"] > time.time() else None
    except Exception:
        return None


def read_token(token: str) -> int | None:
    data = read_claims(token)
    return int(data["uid"]) if data else None


def public_user(row) -> dict:
    return {"id": row["id"], "name": row["name"], "email": row["email"], "created_at": row["created_at"]}


def user_from_request(request: Request) -> dict | None:
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else request.query_params.get("token", "")
    data = read_claims(token) if token else None
    if not data:
        return None
    email = (data.get("email") or "").strip().lower()
    with _conn() as c:
        row = c.execute("SELECT * FROM team_users WHERE id=?", (int(data["uid"]),)).fetchone()
        if row and (not email or row["email"] == email):
            return public_user(row)
        if not email:
            return None
        # The server lost its data (restart / new instance): look for the account in the saved state first,
        # and only as a last resort restore it from the signed token (without a password).
        row = c.execute("SELECT * FROM team_users WHERE email=?", (email,)).fetchone()
    if not row:
        try:
            import persist
            persist.pull(force=True)
        except Exception:
            pass
    with _conn() as c:
        row = row or c.execute("SELECT * FROM team_users WHERE id=? AND email=?", (int(data["uid"]), email)).fetchone() \
            or c.execute("SELECT * FROM team_users WHERE email=?", (email,)).fetchone()
        if not row:
            c.execute("INSERT INTO team_users (name, email, password_hash, created_at) VALUES (?,?,?,?)",
                      (data.get("name") or email.split("@")[0], email, "restored$" + secrets.token_hex(8), _now()))
            row = c.execute("SELECT * FROM team_users WHERE email=?", (email,)).fetchone()
    return public_user(row)


# ---------- activity ----------
def project_name_for(project_id: str | None = None, history_id: str | None = None) -> str:
    try:
        with _conn() as c:
            if history_id:
                r = c.execute("SELECT project_name FROM project_memory WHERE id=?", (history_id,)).fetchone()
                if r:
                    return r["project_name"]
            if project_id:
                r = c.execute("SELECT name FROM studio_projects WHERE project_id=?", (project_id,)).fetchone()
                if r and r["name"]:
                    return r["name"]
                r = c.execute("SELECT project_name FROM project_memory WHERE outcome LIKE ? ORDER BY rowid DESC LIMIT 1", (f'%"project_id": "{project_id}"%',)).fetchone()
                if r:
                    return r["project_name"]
    except sqlite3.Error:
        pass
    return project_id or history_id or ""


def record(user: dict | None, action: str, *, project_id=None, history_id=None, project_name=None, detail="", own: bool = False) -> None:
    if not user:
        return
    name = project_name or project_name_for(project_id, history_id)
    with _conn() as c:
        c.execute("INSERT INTO team_activity (user_id, user_name, action, project_id, history_id, project_name, detail, created_at) VALUES (?,?,?,?,?,?,?,?)",
                  (user["id"], user["name"], action, project_id, history_id, name, (detail or "")[:300], _now()))
        if own and project_id:
            c.execute("INSERT OR IGNORE INTO team_owner (project_id, history_id, user_id, user_name, created_at) VALUES (?,?,?,?,?)", (project_id, history_id, user["id"], user["name"], _now()))


def _aware(stamp: str | None) -> str | None:
    """History rows were saved in the server's local time without an offset; add it so browsers in any timezone show the right time."""
    try:
        d = datetime.fromisoformat(stamp)
        return (d.astimezone() if d.tzinfo is None else d).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return stamp


def _json(raw: bytes):
    try:
        return json.loads(raw.decode() or "null")
    except Exception:
        return None


def _classify(method: str, path: str):
    """Map a request to (action, id_kind) or None. id_kind says what the path's id means."""
    if method == "POST" and path == "/api/generate":
        return "generated (Initiatives)", None
    if method == "POST" and path == "/api/studio/generate":
        return "generated (Studio)", None
    m = re.fullmatch(r"/api/studio/projects/([\w-]+)/refine", path)
    if method == "POST" and m:
        return "refined", ("history", m.group(1))
    m = re.fullmatch(r"/api/studio/runs/([\w-]+)/(start|stop|verify)", path)
    if method == "POST" and m:
        return {"start": "ran", "stop": "stopped run of", "verify": "verified"}[m.group(2)], ("project", m.group(1))
    m = re.fullmatch(r"/api/projects/([\w-]+)/(file|apply-ai-edits)", path)
    if method in ("PUT", "POST") and m:
        return ("edited a file in" if m.group(2) == "file" else "applied AI edits to"), ("history", m.group(1))
    m = re.fullmatch(r"/api/memory/([\w-]+)", path)
    if method == "DELETE" and m:
        return "deleted", ("history", m.group(1))
    m = re.fullmatch(r"/api/download/([\w-]+)", path)
    if method == "GET" and m:
        return "downloaded", ("project", m.group(1))
    return None


class TeamMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if request.method == "OPTIONS" or not path.startswith("/api/") or any(path == p or path.startswith(p + "/") for p in PUBLIC):
            return await call_next(request)
        user = user_from_request(request)
        if auth_enabled() and not user:
            return JSONResponse({"detail": "Please log in to use the team workspace."}, status_code=401)
        kind = _classify(request.method, path)
        if not kind:
            return await call_next(request)
        action, ident = kind
        name_before = ""
        if ident:  # resolve the name now - a delete removes it
            name_before = project_name_for(ident[1] if ident[0] == "project" else None, ident[1] if ident[0] == "history" else None)
        req_body = _json(await request.body()) if request.method in ("POST", "PUT") else None
        resp = await call_next(request)
        if resp.status_code >= 400 or user is None:
            return resp
        data = None
        if request.method != "GET":
            raw = b"".join([chunk async for chunk in resp.body_iterator])
            data = _json(raw)
            headers = {k: v for k, v in resp.headers.items() if k.lower() != "content-length"}
            resp = Response(raw, status_code=resp.status_code, headers=headers, media_type=resp.media_type)
        try:
            detail = ""
            if isinstance(req_body, dict):
                detail = str(req_body.get("instruction") or req_body.get("prompt") or req_body.get("path") or "")
            if path == "/api/generate" and isinstance(data, dict):
                b = data.get("build") or {}
                record(user, action, project_id=b.get("project_id"), project_name=(data.get("requirements") or {}).get("project_name"), detail=detail, own=True)
            elif path == "/api/studio/generate" and isinstance(data, dict):
                record(user, action, project_id=data.get("project_id"), history_id=data.get("history_id"), project_name=(data.get("blueprint") or {}).get("name"), detail=detail, own=True)
            elif ident:
                pid = ident[1] if ident[0] == "project" else None
                hid = ident[1] if ident[0] == "history" else None
                record(user, action, project_id=pid, history_id=hid, project_name=name_before, detail=detail)
        except Exception as exc:  # logging must never break a request
            print(f"[team] activity not recorded: {exc}")
        return resp


def install(app) -> None:
    """Add the middleware *inside* the CORS layer, so 401 answers still carry CORS headers."""
    app.user_middleware.append(Middleware(TeamMiddleware))
    app.include_router(router)


# ---------- API ----------
class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=6, max_length=100)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=100)


@router.post("/signup")
def signup(req: SignupRequest):
    email = req.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "Enter a valid email address.")
    with _conn() as c:
        existing = c.execute("SELECT * FROM team_users WHERE email=?", (email,)).fetchone()
        if existing and existing["password_hash"].startswith("restored$"):  # restored from a session token: let the owner set a password again
            c.execute("UPDATE team_users SET name=?, password_hash=?, last_login=? WHERE id=?", (req.name.strip(), hash_password(req.password), _now(), existing["id"]))
            row = c.execute("SELECT * FROM team_users WHERE id=?", (existing["id"],)).fetchone()
            user = public_user(row)
            return {"token": make_token(user["id"], user["name"], user["email"]), "user": user}
        if existing:
            raise HTTPException(409, "An account with this email already exists. Log in instead.")
        cur = c.execute("INSERT INTO team_users (name, email, password_hash, created_at, last_login) VALUES (?,?,?,?,?)", (req.name.strip(), email, hash_password(req.password), _now(), _now()))
        row = c.execute("SELECT * FROM team_users WHERE id=?", (cur.lastrowid,)).fetchone()
    user = public_user(row)
    record(user, "joined the team")
    return {"token": make_token(user["id"], user["name"], user["email"]), "user": user}


@router.post("/login")
def login(req: LoginRequest):
    email = req.email.strip().lower()
    now = time.time()
    recent = [t for t in _fails.get(email, []) if now - t < 900]
    if len(recent) >= 8:
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    with _conn() as c:
        row = c.execute("SELECT * FROM team_users WHERE email=?", (email,)).fetchone()
        if row and row["password_hash"].startswith("restored$"):
            raise HTTPException(409, "This account has no password saved yet. Tap \"New here? Create an account\" and sign up "
                                     "again with the same email to set your password - your projects stay.")
        if not row or not verify_password(req.password, row["password_hash"]):
            _fails[email] = recent + [now]
            raise HTTPException(401, "Wrong email or password.")
        c.execute("UPDATE team_users SET last_login=? WHERE id=?", (_now(), row["id"]))
    _fails.pop(email, None)
    user = public_user(row)
    record(user, "logged in")
    return {"token": make_token(user["id"], user["name"], user["email"]), "user": user}


@router.get("/me")
def me(request: Request):
    user = user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in.")
    return {"user": user}


@router.get("/members")
def members():
    with _conn() as c:
        rows = c.execute("""SELECT u.id, u.name, u.email, u.created_at, u.last_login,
            (SELECT COUNT(*) FROM team_owner o WHERE o.user_id=u.id) AS projects,
            (SELECT COUNT(*) FROM team_activity a WHERE a.user_id=u.id AND a.action NOT IN ('logged in','joined the team')) AS actions,
            (SELECT MAX(created_at) FROM team_activity a WHERE a.user_id=u.id) AS last_active
            FROM team_users u ORDER BY u.id""").fetchall()
    return {"members": [dict(r) for r in rows]}


@router.get("/activity")
def activity(user_id: int | None = None, project_id: str | None = None, limit: int = 100, include_logins: bool = False):
    limit = max(1, min(limit, 500))
    sql, args = "SELECT * FROM team_activity WHERE 1=1", []
    if user_id:
        sql += " AND user_id=?"
        args.append(user_id)
    if project_id:
        sql += " AND project_id=?"
        args.append(project_id)
    if not include_logins:
        sql += " AND action NOT IN ('logged in')"
    with _conn() as c:
        rows = c.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
    return {"activity": [dict(r) for r in rows]}


@router.get("/projects")
def team_projects(user_id: int | None = None):
    """Every saved project (Studio and Initiatives) with the member who created it."""
    out = []
    with _conn() as c:
        owners = {r["project_id"]: dict(r) for r in c.execute("SELECT * FROM team_owner")}
        studio = {r["history_id"]: dict(r) for r in c.execute("SELECT history_id, project_id, version, platform, updated_at FROM studio_projects")}
        rows = c.execute("SELECT id, project_name, prompt, outcome, created_at FROM project_memory ORDER BY rowid DESC LIMIT 300").fetchall()
    for r in rows:
        pid = (studio.get(r["id"]) or {}).get("project_id")
        if not pid:
            o = _json((r["outcome"] or "").encode()) or {}
            pid = ((o.get("build") or {}) if isinstance(o, dict) else {}).get("project_id")
        owner = owners.get(pid) or {}
        if user_id and owner.get("user_id") != user_id:
            continue
        out.append({"history_id": r["id"], "project_id": pid, "name": r["project_name"], "prompt": (r["prompt"] or "")[:200], "created_at": _aware(r["created_at"]),
                    "kind": "studio" if r["id"] in studio else "initiative", "created_by": owner.get("user_name") or "Before accounts existed", "created_by_id": owner.get("user_id")})
    return {"projects": out}