"""Authentication: PBKDF2 password hashes + signed JWT bearer tokens."""
import hashlib
import hmac
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import insert, select

from . import config
from .database import engine, users

router = APIRouter(prefix="/api/auth")
_attempts: dict[str, list[float]] = {}
_lock = threading.Lock()


def hash_password(password: str, salt: bytes | None = None, iterations: int = 200_000) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations, 32)
    return f"pbkdf2${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        cand = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters), 32)
        return hmac.compare_digest(cand.hex(), digest)
    except Exception:
        return False


def ensure_admin():
    with engine.begin() as c:
        if c.execute(select(users.c.id).limit(1)).first():
            return
        c.execute(insert(users).values(email=config.ADMIN_EMAIL, name="Administrator", role="admin", password_hash=hash_password(config.ADMIN_PASSWORD)))
    if config.ADMIN_PASSWORD == "admin123":
        print("WARNING: default admin created (admin@example.com / admin123). Set ADMIN_EMAIL / ADMIN_PASSWORD before going live.")


def make_token(email: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=config.TOKEN_HOURS)
    return jwt.encode({"sub": email, "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def require_user(request: Request):
    if not config.AUTH_REQUIRED:
        return None
    h = request.headers.get("authorization", "")
    token = h[7:] if h.lower().startswith("bearer ") else request.query_params.get("token", "")
    try:
        email = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])["sub"]
        with engine.connect() as c:
            row = c.execute(select(users).where(users.c.email == email)).mappings().first()
        if not row:
            raise ValueError("no user")
        return dict(row)
    except Exception:
        raise HTTPException(401, "Please sign in again.")


@router.get("/config")
def auth_config():
    return {"auth_required": config.AUTH_REQUIRED}


@router.post("/login")
async def login(request: Request):
    ip = request.client.host if request.client else "?"
    now = time.time()
    with _lock:
        fails = [t for t in _attempts.get(ip, []) if now - t < 900]
        if len(fails) >= 8:
            raise HTTPException(429, "Too many attempts. Try again in a few minutes.")
    try:
        body = await request.json()
    except Exception:
        body = {}
    email = str(body.get("email", "")).strip().lower()
    with engine.connect() as c:
        row = c.execute(select(users).where(users.c.email == email)).mappings().first()
    if not row or not verify_password(str(body.get("password", "")), row["password_hash"]):
        with _lock:
            _attempts[ip] = fails + [now]
        raise HTTPException(401, "Incorrect email or password.")
    with _lock:
        _attempts.pop(ip, None)
    return {"token": make_token(row["email"]), "user": {"email": row["email"], "name": row["name"], "role": row["role"]}}


@router.get("/me")
def me(user=Depends(require_user)):
    return {"email": user["email"], "name": user["name"], "role": user["role"]} if user else {"email": "local", "name": "Local user", "role": "admin"}
