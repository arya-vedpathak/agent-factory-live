"""Self-contained live-preview page: engine bundle + blueprint + demo data inlined; runs entirely in the browser (no backend)."""
from __future__ import annotations

import json

from .emitters.assemble import ENGINE_DIR


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def engine_ready() -> bool:
    return (ENGINE_DIR / "engine.iife.js").exists()


def build_preview_html(bp: dict, seed: dict) -> str:
    js = (ENGINE_DIR / "engine.iife.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    css = (ENGINE_DIR / "engine.css").read_text(encoding="utf-8") if (ENGINE_DIR / "engine.css").exists() else ""
    title = bp["name"].replace("<", "&lt;")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{title}</title><style>{css}</style></head><body><div id=\"root\"></div>"
            f'<script>window.__ENGINE__={{mode:"local",blueprint:{_json(bp)},seed:{_json(seed)}}};</script><script>{js}</script></body></html>')
