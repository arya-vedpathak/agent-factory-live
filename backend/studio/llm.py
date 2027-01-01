"""Unsloth Studio client (OpenAI-compatible API) with no third-party dependency (plain HTTP), retries, JSON repair and honest diagnostics.

Settings come from backend/.env (or the real environment):
  UNSLOTH_API_KEY   sk-unsloth-...                      (required)
  UNSLOTH_BASE_URL  http://localhost:8888/v1            (default - where `unsloth studio` listens)
  UNSLOTH_MODEL     gemma-4-E2B-it-GGUF                 (default)
The key is never logged or returned by any endpoint."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from .env import ENV_FILE, ensure_env

DEFAULT_BASE = "http://localhost:8888/v1"
DEFAULT_MODEL = "gemma-4-E2B-it-GGUF"
PROVIDER = "Unsloth"


class LLMError(RuntimeError):
    pass


def config() -> dict:
    ensure_env()
    base = os.environ.get("UNSLOTH_BASE_URL", "").strip().strip("\"'").rstrip("/") or DEFAULT_BASE
    if not base.endswith("/v1"):
        base += "/v1"
    return {"key": os.environ.get("UNSLOTH_API_KEY", "").strip().strip("\"'"),
            "model": os.environ.get("UNSLOTH_MODEL", "").strip() or DEFAULT_MODEL, "base": base}


_REACH: dict = {"at": 0.0, "ok": False, "base": ""}


def reachable(max_age: float = 20.0) -> bool:
    """Quick TCP check (2.5 s) of the Unsloth server, cached briefly, so a sleeping or offline machine
    does not make every build wait for long HTTP timeouts."""
    import socket
    from urllib.parse import urlparse
    cfg = config()
    now = time.time()
    if _REACH["base"] == cfg["base"] and now - _REACH["at"] < max_age:
        return _REACH["ok"]
    u = urlparse(cfg["base"])
    ok = False
    try:
        with socket.create_connection((u.hostname, u.port or (443 if u.scheme == "https" else 80)), timeout=2.5):
            ok = True
    except OSError:
        ok = False
    _REACH.update(at=now, ok=ok, base=cfg["base"])
    return ok


def available() -> bool:
    """True when a key is set and the Unsloth server answers. Builds fall back to tested blueprints otherwise."""
    return bool(config()["key"]) and reachable()


def _post(url: str, payload: dict, key: str, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "agent-factory-studio/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _extract_json(text: str):
    text = (text or "").strip()
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    s, e = text.find("{"), text.rfind("}")
    if s != -1 and e > s:
        chunk = text[s:e + 1]
        for candidate in (chunk, re.sub(r",\s*([}\]])", r"\1", chunk)):  # also repair trailing commas
            try:
                return json.loads(candidate)
            except ValueError:
                continue
    return None


def chat_text(system: str, user: str, *, max_tokens: int = 1500, timeout: float = 120.0, temperature: float = 0.4):
    """Return (text | None, error | None)."""
    cfg = config()
    if not cfg["key"]:
        return None, "UNSLOTH_API_KEY is not set"
    payload = {"model": cfg["model"], "temperature": temperature, "max_tokens": max_tokens, "stream": False,
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    err = _call(cfg, payload, timeout)
    if isinstance(err, str):
        return None, err
    return err["choices"][0]["message"].get("content") or "", None


def _call(cfg: dict, payload: dict, timeout: float):
    """POST with retries. Returns the response dict, or an error string."""
    url = cfg["base"] + "/chat/completions"
    last = "unknown error"
    for attempt in range(3):
        try:
            return _post(url, payload, cfg["key"], timeout)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode()[:300]
            except Exception:
                pass
            last = f"HTTP {e.code}: {body}"
            if e.code in (401, 403):
                return f"Unsloth rejected the API key (HTTP {e.code}). Check UNSLOTH_API_KEY in backend/.env"
            if e.code == 404 and payload.get("model") != "default":
                payload = {**payload, "model": "default"}  # Unsloth accepts "default" for the loaded model
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return last
        except urllib.error.URLError as e:
            return (f"Cannot reach Unsloth Studio at {cfg['base']} ({e.reason}). Start it with `unsloth studio` "
                    f"and, if it runs on another port/host, set UNSLOTH_BASE_URL in backend/.env")
        except Exception as e:  # timeout / bad JSON
            last = f"{type(e).__name__}: {e}"
            if attempt < 2:
                time.sleep(1.0)
                continue
    return last


def chat_json(system: str, user: str, *, max_tokens: int = 3500, timeout: float = 180.0, temperature: float = 0.2):
    """Return (parsed_json | None, error_message | None). Small local models sometimes wrap or break JSON, so we repair and retry once."""
    cfg = config()
    if not cfg["key"]:
        return None, "UNSLOTH_API_KEY is not set"
    last = "model returned non-JSON output"
    for attempt in range(2):
        sys_msg = system + "\nReturn ONLY one valid JSON object. No prose, no markdown fences."
        if attempt:
            sys_msg += " Your previous answer was not valid JSON; answer again with JSON only."
        payload = {"model": cfg["model"], "temperature": temperature if not attempt else 0, "max_tokens": max_tokens, "stream": False,
                   "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": user}]}
        res = _call(cfg, payload, timeout)
        if isinstance(res, str):
            return None, res
        try:
            parsed = _extract_json(res["choices"][0]["message"].get("content") or "")
        except (KeyError, IndexError, TypeError):
            parsed = None
        if isinstance(parsed, dict):
            return parsed, None
    return None, last


def status(test: bool = False) -> dict:
    cfg = config()
    out = {"provider": PROVIDER, "configured": bool(cfg["key"]), "model": cfg["model"], "base_url": cfg["base"], "env_file_found": ENV_FILE.exists()}
    if cfg["key"] and not test:
        out["server_up"] = reachable()
    if test and cfg["key"]:
        text, err = chat_text("Reply with the single word: ok", "ping", max_tokens=20, timeout=60)
        out["reachable"] = text is not None
        if err:
            out["error"] = err
    return out
