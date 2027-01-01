"""Robust .env loading. Handles a UTF-8 BOM (common when .env is saved on Windows), quotes and stray whitespace.
Reads backend/.env without modifying it, and exports the values to os.environ (existing real env vars win)."""
from __future__ import annotations

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
_loaded = False


def parse_env(text: str) -> dict[str, str]:
    out = {}
    for line in text.lstrip("﻿").splitlines():
        line = line.strip().lstrip("﻿")
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        elif " #" in v:
            v = v.split(" #", 1)[0].strip()
        if k:
            out[k] = v
    return out


def ensure_env(force: bool = False) -> None:
    global _loaded
    if _loaded and not force:
        return
    _loaded = True
    try:
        data = parse_env(ENV_FILE.read_text(encoding="utf-8-sig"))
    except OSError:
        return
    for k, v in data.items():
        if v and not os.environ.get(k, "").strip():
            os.environ[k] = v
