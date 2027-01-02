"""AI engine client (OpenAI-compatible HTTP, no third-party dependency) with retries, JSON repair and honest diagnostics.

Two engines can be used, chosen on the Agent Monitoring page (saved for the whole team):
  Unsloth Studio (local / tunnel)  UNSLOTH_API_KEY, UNSLOTH_BASE_URL (default http://localhost:8888/v1), UNSLOTH_MODEL
  Groq (cloud, always on)          GROQ_API_KEY, GROQ_MODEL (optional - picked from Groq's live model list if empty)
  "auto" uses Unsloth when it answers, otherwise Groq.
Keys are never logged or returned by any endpoint."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from .env import ENV_FILE, ensure_env

DEFAULT_BASE = "http://localhost:8888/v1"
DEFAULT_MODEL = "gemma-4-E2B-it-GGUF"
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_PREFERRED = ("llama-3.3-70b-versatile", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant")
PROVIDER = "Unsloth"
LABELS = {"unsloth": "Unsloth Studio", "groq": "Groq", "auto": "Auto"}
CHOICES = ("auto", "unsloth", "groq")


class LLMError(RuntimeError):
    pass


def _env(name: str) -> str:
    return os.environ.get(name, "").strip().strip("\"'")


def _out_dir() -> Path:
    return Path(os.environ.get("FACTORY_OUTPUTS") or str(Path(__file__).resolve().parents[1] / "outputs"))


def _choice_file() -> Path:
    return _out_dir() / "ai_provider.json"


SETTING_FIELDS = {"unsloth": ("base", "key", "model"), "groq": ("key", "model")}
ENV_NAMES = {("unsloth", "base"): "UNSLOTH_BASE_URL", ("unsloth", "key"): "UNSLOTH_API_KEY", ("unsloth", "model"): "UNSLOTH_MODEL",
             ("groq", "key"): "GROQ_API_KEY", ("groq", "model"): "GROQ_MODEL"}


def _settings_file() -> Path:
    return _out_dir() / "ai_settings.json"


def saved_settings() -> dict:
    try:
        data = json.loads(_settings_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _val(provider: str, field: str) -> str:
    """A value saved on the Agent Monitoring page wins; otherwise the environment variable."""
    v = str((saved_settings().get(provider) or {}).get(field) or "").strip()
    return v or _env(ENV_NAMES[(provider, field)])


def save_settings(changes: dict) -> None:
    """changes = {"unsloth": {"base": "...", "key": "...", "model": "..."}, "groq": {...}}.
    A missing or empty key leaves the stored key as it is; "clear_key": true removes it."""
    data = saved_settings()
    for provider, fields in SETTING_FIELDS.items():
        inc = changes.get(provider) or {}
        cur = dict(data.get(provider) or {})
        for f in fields:
            if f not in inc:
                continue
            v = str(inc.get(f) or "").strip().strip("\"'")
            if f == "key" and not v:
                continue
            if f == "base" and v:
                if not v.startswith(("http://", "https://")):
                    raise ValueError("Server address must start with http:// or https://")
                v = v.rstrip("/")
            cur[f] = v
        if inc.get("clear_key"):
            cur.pop("key", None)
        data[provider] = cur
    f = _settings_file(); f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data), encoding="utf-8")
    _REACH.update(at=0.0); _GROQ_MODEL.update(at=0.0)


def public_settings() -> dict:
    """What the UI may see: addresses and models, never the keys (only whether one is set, and its last 4 characters)."""
    out = {}
    for provider, fields in SETTING_FIELDS.items():
        cfg = provider_config(provider)
        key = cfg["key"]
        saved = saved_settings().get(provider) or {}
        out[provider] = {"base": cfg["base"], "model": _val(provider, "model"), "model_in_use": cfg["model"],
                         "key_set": bool(key), "key_hint": ("…" + key[-4:]) if len(key) >= 8 else ("set" if key else ""),
                         "key_source": "saved" if saved.get("key") else ("environment" if key else "none")}
        if "base" not in fields:
            out[provider].pop("base")
    return out


def get_choice() -> str:
    try:
        c = json.loads(_choice_file().read_text(encoding="utf-8")).get("provider", "auto")
        return c if c in CHOICES else "auto"
    except Exception:
        return "auto"


def set_choice(provider: str) -> str:
    if provider not in CHOICES:
        raise ValueError("provider must be auto, unsloth or groq")
    f = _choice_file(); f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"provider": provider}), encoding="utf-8")
    _REACH.update(at=0.0)
    return provider


_GROQ_MODEL: dict = {"name": "", "at": 0.0}


def _groq_model(key: str) -> str:
    """GROQ_MODEL if set, else the best model Groq currently offers (its list changes, so ask it; cached 1 h)."""
    if _val("groq", "model"):
        return _val("groq", "model")
    if _GROQ_MODEL["name"] and time.time() - _GROQ_MODEL["at"] < 3600:
        return _GROQ_MODEL["name"]
    name = GROQ_PREFERRED[0]
    try:
        req = urllib.request.Request(GROQ_BASE + "/models", headers={"Authorization": f"Bearer {key}", "User-Agent": "agent-factory-studio/2.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            ids = [m.get("id", "") for m in json.loads(r.read().decode()).get("data", []) if m.get("active", True)]
        pick = next((m for m in GROQ_PREFERRED if m in ids), None) or next((m for m in ids if "llama" in m or "gpt-oss" in m), None)
        name = pick or (ids[0] if ids else name)
    except Exception:
        pass
    _GROQ_MODEL.update(name=name, at=time.time())
    return name


def provider_config(provider: str) -> dict:
    ensure_env()
    if provider == "groq":
        key = _val("groq", "key")
        return {"provider": "groq", "label": LABELS["groq"], "key": key, "model": _groq_model(key) if key else (_val("groq", "model") or GROQ_PREFERRED[0]),
                "base": GROQ_BASE, "key_name": "the Groq API key"}
    base = _val("unsloth", "base").rstrip("/") or DEFAULT_BASE
    if not base.endswith("/v1"):
        base += "/v1"
    return {"provider": "unsloth", "label": LABELS["unsloth"], "key": _val("unsloth", "key"),
            "model": _val("unsloth", "model") or DEFAULT_MODEL, "base": base, "key_name": "the Unsloth API key"}


def active_provider() -> str:
    c = get_choice()
    if c != "auto":
        return c
    u = provider_config("unsloth")
    if u["key"] and _tcp_ok(u["base"]):
        return "unsloth"
    return "groq" if _val("groq", "key") else "unsloth"


def config() -> dict:
    """Settings of the engine in use right now (see active_provider)."""
    return provider_config(active_provider())


_REACH: dict = {"at": 0.0, "ok": False, "base": ""}


def _tcp_ok(base: str, max_age: float = 20.0) -> bool:
    """Quick TCP check (2.5 s) of a server, cached briefly, so an offline machine does not make builds wait."""
    import socket
    from urllib.parse import urlparse
    now = time.time()
    if _REACH["base"] == base and now - _REACH["at"] < max_age:
        return _REACH["ok"]
    u = urlparse(base)
    try:
        with socket.create_connection((u.hostname, u.port or (443 if u.scheme == "https" else 80)), timeout=2.5):
            ok = True
    except OSError:
        ok = False
    _REACH.update(at=now, ok=ok, base=base)
    return ok


def reachable(max_age: float = 20.0) -> bool:
    cfg = config()
    return True if cfg["provider"] == "groq" else _tcp_ok(cfg["base"], max_age)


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


def chat_text(system: str, user: str, *, max_tokens: int = 1500, timeout: float = 120.0, temperature: float = 0.4, provider: str | None = None):
    """Return (text | None, error | None)."""
    cfg = provider_config(provider) if provider else config()
    if not cfg["key"]:
        return None, f"{cfg['key_name']} is not set"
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
                return f"{cfg['label']} rejected the API key (HTTP {e.code}). Check {cfg['key_name']}."
            if e.code == 404 and cfg["provider"] == "unsloth" and payload.get("model") != "default":
                payload = {**payload, "model": "default"}  # Unsloth accepts "default" for the loaded model
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return last
        except urllib.error.URLError as e:
            if cfg["provider"] == "groq":
                return f"Cannot reach Groq at {cfg['base']} ({e.reason})."
            return (f"Cannot reach Unsloth Studio at {cfg['base']} ({e.reason}). Start it with `unsloth studio` "
                    f"and, if it runs on another port/host, set UNSLOTH_BASE_URL")
        except (TimeoutError, OSError) as e:  # the model is too slow / connection dropped: retrying only doubles the wait
            return (f"{cfg['label']} at {cfg['base']} did not answer in {int(timeout)} s ({type(e).__name__}). "
                    "The model may still be loading or the machine is busy; try again in a minute.")
        except Exception as e:  # bad JSON
            last = f"{type(e).__name__}: {e}"
            if attempt < 2:
                time.sleep(1.0)
                continue
    return last


def chat_json(system: str, user: str, *, max_tokens: int = 3500, timeout: float = 180.0, temperature: float = 0.2):
    """Return (parsed_json | None, error_message | None). Small local models sometimes wrap or break JSON, so we repair and retry once."""
    cfg = config()
    if not cfg["key"]:
        return None, f"{cfg['key_name']} is not set"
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


def status(test: bool = False, provider: str | None = None) -> dict:
    choice = get_choice()
    active = provider or active_provider()
    cfg = provider_config(active)
    out = {"provider": cfg["label"], "provider_id": active, "choice": choice, "configured": bool(cfg["key"]),
           "model": cfg["model"], "base_url": cfg["base"], "env_file_found": ENV_FILE.exists(),
           "options": [{"id": p, "label": LABELS[p], "configured": bool(provider_config(p)["key"]) if p != "auto" else True} for p in CHOICES]}
    if cfg["key"] and not test:
        out["server_up"] = True if active == "groq" else _tcp_ok(cfg["base"])
    if test and cfg["key"]:
        text, err = chat_text("Reply with the single word: ok", "ping", max_tokens=20, timeout=40, provider=active)
        out["reachable"] = text is not None
        if err:
            out["error"] = err
    return out
