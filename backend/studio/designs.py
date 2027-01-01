"""Look & feel for generated apps: six built-in design styles, automatic variety, and designs taken from a reference image.

A design is plain data: layout (sidebar / topnav / floating), card style, font, density and a dictionary of CSS variables.
The engine applies it as-is, so the browser preview and the downloaded project always look identical.
`sanitize` is the only way a design gets into a blueprint, so a model-written or hand-edited design can never inject CSS."""
from __future__ import annotations

import hashlib
import re

LAYOUTS = ("sidebar", "topnav", "floating")
CARDS = ("flat", "shadow", "glass", "outline")
FONTS = ("sans", "serif", "rounded", "mono")
DENSITIES = ("cozy", "compact")
KPIS = ("plain", "tint")
RADII = {"sharp": 4, "soft": 12, "round": 20}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
FONT_STACKS = {
    "sans": ('Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', None),
    "serif": ('Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', '"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif'),
    "rounded": ('ui-rounded,"Nunito","Segoe UI",system-ui,sans-serif', 'ui-rounded,"Nunito","Segoe UI",system-ui,sans-serif'),
    "mono": ('Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', 'ui-monospace,"SF Mono",Menlo,Consolas,monospace'),
}
# Variables the engine may receive, and what a value may look like.
_VALUE = re.compile(r"^(#[0-9a-fA-F]{6}|rgba?\([0-9., %]+\)|[0-9]{1,3}px|none|linear-gradient\([#0-9a-zA-Z.,%() ]{1,200}\))$")
ALLOWED_VARS = {"--bg", "--bg-image", "--card", "--text", "--muted", "--line", "--radius", "--side-bg", "--side-text", "--side-muted", "--side-active", "--side-accent",
                *[f"--c{i}" for i in range(8)]}


# ---------- colour maths ----------
def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _hex(r: float, g: float, b: float) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def mix(a: str, b: str, t: float) -> str:
    """t=0 -> a, t=1 -> b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(*[x + (y - x) * t for x, y in zip(ra, rb)])


def luminance(h: str) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def on_color(bg: str) -> str:
    """Readable text colour for a background."""
    return "#0f172a" if luminance(bg) > 0.42 else "#f1f5f9"


def rgba(h: str, a: float) -> str:
    r, g, b = _rgb(h)
    return f"rgba({r},{g},{b},{a})"


def _ok(h) -> bool:
    return isinstance(h, str) and bool(HEX.match(h))


DEFAULT_CHART = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#ec4899"]


def _chart_palette(accent: str, extra: list[str] | None = None) -> list[str]:
    out = [accent] + [c for c in (extra or []) if _ok(c) and c.lower() != accent.lower()]
    for c in DEFAULT_CHART:
        if len(out) >= 8:
            break
        if c.lower() not in [o.lower() for o in out]:
            out.append(c)
    return out[:8]


# ---------- presets ----------
PRESETS = {
    "classic": {"label": "Classic", "mode": "light", "layout": "sidebar", "card": "flat", "font": "sans", "density": "cozy", "kpi": "plain", "radius": 12, "bg": "#f6f7fb", "surface": "#ffffff", "side": None},
    "midnight": {"label": "Midnight", "mode": "dark", "layout": "sidebar", "card": "outline", "font": "sans", "density": "cozy", "kpi": "plain", "radius": 10, "bg": "#0b0f1a", "surface": "#131a2b", "side": "#0e1424"},
    "aurora": {"label": "Aurora", "mode": "light", "layout": "floating", "card": "glass", "font": "rounded", "density": "cozy", "kpi": "tint", "radius": 20, "bg": "#eef2ff", "surface": "#ffffff", "side": None, "gradient": ("#e0e7ff", "#fce7f3")},
    "paper": {"label": "Paper", "mode": "light", "layout": "topnav", "card": "shadow", "font": "serif", "density": "compact", "kpi": "plain", "radius": 6, "bg": "#faf7f2", "surface": "#fffefb", "side": None},
    "vivid": {"label": "Vivid", "mode": "light", "layout": "sidebar", "card": "shadow", "font": "rounded", "density": "cozy", "kpi": "tint", "radius": 16, "bg": "#f4f5fb", "surface": "#ffffff", "side": "accent"},
    "neon": {"label": "Neon", "mode": "dark", "layout": "topnav", "card": "glass", "font": "mono", "density": "compact", "kpi": "tint", "radius": 4, "bg": "#07070d", "surface": "#12121c", "side": "#0c0c14", "gradient": ("#0d0b1f", "#07070d")},
}
ORDER = list(PRESETS)


def pick_preset(seed_text: str) -> str:
    """Stable per project (same name -> same look) but different between projects."""
    h = int(hashlib.sha1((seed_text or "app").strip().lower().encode()).hexdigest(), 16)
    return ORDER[h % len(ORDER)]


def _vars(*, mode: str, bg: str, surface: str, accent: str, radius: int, side: str | None, card: str, gradient=None, palette=None, text=None) -> dict:
    dark = mode == "dark"
    text = text if _ok(text) else on_color(bg)
    muted = mix(text, bg, 0.45 if dark else 0.42)
    line = mix(bg, text, 0.16 if dark else 0.10)
    v = {"--bg": bg, "--card": surface, "--text": text, "--muted": muted, "--line": line, "--radius": f"{radius}px"}
    if card == "glass":
        v["--card"] = rgba(surface, 0.58 if not dark else 0.62)
        v["--line"] = rgba(text, 0.12 if not dark else 0.14)
    if gradient:
        v["--bg-image"] = f"linear-gradient(135deg,{gradient[0]},{gradient[1]})"
    if side:
        s_text = on_color(side)
        v.update({"--side-bg": side, "--side-text": s_text, "--side-muted": mix(s_text, side, 0.45), "--side-active": rgba(s_text, 0.14), "--side-accent": s_text if luminance(side) < 0.2 else accent})
        if luminance(side) >= 0.42:
            v["--side-accent"] = accent
    for i, c in enumerate(_chart_palette(accent, palette)):
        v[f"--c{i}"] = c
    return v


def build_from_preset(key: str, accent: str, *, tweaks: dict | None = None) -> dict:
    p = dict(PRESETS.get(key) or PRESETS["classic"])
    tw = tweaks or {}
    mode = tw.get("mode") if tw.get("mode") in ("light", "dark") else p["mode"]
    if mode != p["mode"]:  # same style, other mode
        p["bg"], p["surface"], p["side"] = ("#0d111c", "#151b2b", None) if mode == "dark" else ("#f6f7fb", "#ffffff", None)
        p.pop("gradient", None)
    side = p["side"]
    if side == "accent":
        side = mix(accent, "#000000", 0.42)
    radius = RADII.get(tw.get("radius"), p["radius"])
    card = tw.get("card") if tw.get("card") in CARDS else p["card"]
    layout = tw.get("layout") if tw.get("layout") in LAYOUTS else p["layout"]
    return {"preset": key if key in PRESETS else "classic", "label": p["label"], "mode": mode, "layout": layout, "card": card, "font": p["font"], "density": p["density"], "kpi": p["kpi"],
            "vars": _vars(mode=mode, bg=p["bg"], surface=p["surface"], accent=accent, radius=radius, side=side, card=card, gradient=p.get("gradient")), "source": "preset"}


# ---------- reference image ----------
def build_from_reference(ref: dict, accent_fallback: str, *, tweaks: dict | None = None) -> dict:
    """`ref` is what the browser measured from the picture: dominant colours and rough layout. Everything is re-validated here."""
    ref = ref if isinstance(ref, dict) else {}
    tw = tweaks or {}
    accent = ref.get("accent") if _ok(ref.get("accent")) else accent_fallback
    bg = ref.get("bg") if _ok(ref.get("bg")) else "#f6f7fb"
    mode = tw.get("mode") if tw.get("mode") in ("light", "dark") else ("dark" if luminance(bg) < 0.2 else "light")
    if mode == "dark" and luminance(bg) >= 0.2:
        bg = mix(bg, "#0b0f1a", 0.88)
    if mode == "light" and luminance(bg) < 0.2:
        bg = mix(bg, "#ffffff", 0.9)
    surface = ref.get("surface") if _ok(ref.get("surface")) else (mix(bg, "#ffffff", 0.7) if mode == "light" else mix(bg, "#ffffff", 0.06))
    layout = tw.get("layout") if tw.get("layout") in LAYOUTS else (ref.get("layout") if ref.get("layout") in LAYOUTS else "sidebar")
    side = ref.get("side_bg") if _ok(ref.get("side_bg")) and layout != "topnav" else (ref.get("top_bg") if _ok(ref.get("top_bg")) and layout == "topnav" else None)
    if side is None and mode == "dark" and layout != "topnav":
        side = mix(bg, "#000000", 0.12)  # dark dashboards usually run the menu on the page colour
    text = ref.get("text") if _ok(ref.get("text")) and abs(luminance(ref["text"]) - luminance(bg)) > 0.4 else None
    card = tw.get("card") if tw.get("card") in CARDS else ("flat" if mode == "dark" else "shadow" if luminance(surface) > luminance(bg) + 0.02 else "flat")
    radius = RADII.get(tw.get("radius"), RADII["soft"])
    palette = [c for c in (ref.get("palette") or []) if _ok(c)][:7]
    return {"preset": "reference", "label": "From your reference image", "mode": mode, "layout": layout, "card": card, "font": ref.get("font") if ref.get("font") in FONTS else "sans",
            "density": "compact" if ref.get("density") == "compact" else "cozy", "kpi": "tint" if luminance(side or bg) < 0.2 and mode == "light" else "plain",
            "vars": _vars(mode=mode, bg=bg, surface=surface, accent=accent, radius=radius, side=side, card=card, palette=palette, text=text), "source": "reference", "accent": accent}


def build_design(options: dict, name: str, accent: str) -> dict:
    """Pick the design for one build: reference image > chosen style > automatic variety."""
    tweaks = options.get("design_tweaks") or {}
    ref = options.get("design_ref")
    choice = options.get("design") or "auto"
    if choice == "reference" and isinstance(ref, dict) and ref:
        return sanitize(build_from_reference(ref, accent, tweaks=tweaks), accent)
    key = choice if choice in PRESETS else pick_preset(name)
    return sanitize(build_from_preset(key, accent, tweaks=tweaks), accent)


def sanitize(d, accent: str = "#4f46e5") -> dict | None:
    """Return a safe design dict or None. Used by the blueprint schema for every blueprint."""
    if not isinstance(d, dict):
        return None
    raw_vars = d.get("vars") if isinstance(d.get("vars"), dict) else {}
    vars_ = {k: str(v) for k, v in raw_vars.items() if k in ALLOWED_VARS and isinstance(v, str) and _VALUE.match(v.strip())}
    if "--bg" not in vars_ or "--card" not in vars_ or "--text" not in vars_:
        return None
    font = d.get("font") if d.get("font") in FONTS else "sans"
    return {"preset": re.sub(r"[^a-z0-9_-]", "", str(d.get("preset") or "custom").lower())[:24] or "custom", "label": str(d.get("label") or "Custom")[:40],
            "mode": d.get("mode") if d.get("mode") in ("light", "dark") else "light", "layout": d.get("layout") if d.get("layout") in LAYOUTS else "sidebar",
            "card": d.get("card") if d.get("card") in CARDS else "flat", "font": font, "density": d.get("density") if d.get("density") in DENSITIES else "cozy",
            "kpi": d.get("kpi") if d.get("kpi") in KPIS else "plain", "vars": vars_, "source": "reference" if d.get("source") == "reference" else "preset",
            "fonts": {"body": FONT_STACKS[font][0], "head": FONT_STACKS[font][1]}}


def catalog() -> list[dict]:
    return [{"key": k, "label": p["label"], "mode": p["mode"], "layout": p["layout"], "card": p["card"], "bg": p["bg"], "surface": p["surface"], "side": p["side"] if p["side"] not in (None, "accent") else None,
             "gradient": list(p["gradient"]) if p.get("gradient") else None} for k, p in PRESETS.items()]
