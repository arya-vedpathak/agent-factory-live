"""Blueprint schema: the declarative description of a software product (entities, fields, relations,
computed values, dashboard, branding). Every blueprint - hard-coded, LLM-made or user-edited - goes through
``normalize_blueprint`` before anything consumes it."""
from __future__ import annotations

import keyword
import re
from copy import deepcopy
from typing import Any

SCHEMA_VERSION = 1
FIELD_TYPES = {"string", "text", "int", "float", "percent", "money", "bool", "date", "datetime", "enum", "email", "phone", "url", "ref"}
NUMERIC_TYPES = {"int", "float", "percent", "money"}
AGGS = {"count", "sum", "avg", "min", "max"}
CHART_TYPES = {"bar", "donut", "line"}
RESERVED_NAMES = set(keyword.kwlist) | {"id", "created_at", "updated_at", "metadata", "registry", "constructor", "prototype", "__proto__", "dt", "sa"}
MAX_ENTITIES, MAX_FIELDS = 24, 26
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,38}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
FORMULA_TOKEN_RE = re.compile(r"\s*(\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|[-+*/()])")


class BlueprintError(ValueError):
    """Raised when a blueprint cannot be repaired into something valid."""


def slugify(text: str, fallback: str = "item") -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", str(text or "").strip().lower()).strip("_")
    if s and not s[0].isalpha():
        s = "x_" + s
    return s[:38] or fallback


def labelize(name: str) -> str:
    base = re.sub(r"_id$", "", name)
    return " ".join(w.capitalize() for w in base.split("_") if w) or name


def singularize(word: str) -> str:
    w = word
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "xes", "ches", "shes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def pluralize(word: str) -> str:
    w = word
    if w.endswith("s"):
        return w
    if w.endswith("y") and len(w) > 2 and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    if w.endswith(("x", "ch", "sh")):
        return w + "es"
    return w + "s"


def formula_idents(expr: str) -> list[str]:
    """Identifiers used by a formula; raises BlueprintError unless it is a safe arithmetic expression."""
    expr = str(expr or "")
    if not expr.strip() or len(expr) > 200:
        raise BlueprintError("Formula is empty or too long.")
    pos, idents, depth, prev = 0, [], 0, None
    while pos < len(expr):
        m = FORMULA_TOKEN_RE.match(expr, pos)
        if not m:
            if expr[pos:].strip() == "":
                break
            raise BlueprintError(f"Unsupported character in formula near '{expr[pos:pos+8]}'.")
        tok, pos = m.group(1), m.end()
        if re.match(r"[\d]|[A-Za-z_]", tok):
            if prev in ("operand", "close"):
                raise BlueprintError("Two values next to each other in formula.")
            if re.match(r"[A-Za-z_]", tok):
                idents.append(tok)
            prev = "operand"
        elif tok == "(":
            if prev in ("operand", "close"):
                raise BlueprintError("Missing operator before '('.")
            depth += 1
            prev = "open"
        elif tok == ")":
            depth -= 1
            if depth < 0 or prev in (None, "op", "open"):
                raise BlueprintError("Unbalanced parentheses in formula.")
            prev = "close"
        else:
            if prev not in ("operand", "close"):
                raise BlueprintError("Operator without a left-hand value.")
            prev = "op"
    if depth != 0 or prev not in ("operand", "close"):
        raise BlueprintError("Formula is incomplete.")
    return idents


def _clean_default(ftype: str, default: Any, options: list[str]):
    if default in (None, ""):
        return None
    if ftype == "enum":
        return default if default in options else None
    if ftype == "int":
        try:
            return int(default)
        except (TypeError, ValueError):
            return None
    if ftype in ("float", "percent", "money"):
        try:
            return float(default)
        except (TypeError, ValueError):
            return None
    if ftype == "bool":
        return str(default).lower() in ("1", "true", "yes")
    if ftype in ("date", "datetime"):
        return "today" if str(default).lower() in ("today", "now") else None
    return str(default)[:200]


def _normalize_field(raw: dict, taken: set[str]) -> dict | None:
    if not isinstance(raw, dict):
        return None
    name = slugify(raw.get("name", ""), "")
    if not name or name in taken or name in RESERVED_NAMES or not NAME_RE.match(name):
        return None
    ftype = str(raw.get("type", "string")).lower()
    if ftype not in FIELD_TYPES:
        ftype = "string"
    options: list[str] = []
    if ftype == "enum":
        options = list(dict.fromkeys(str(o).strip()[:40] for o in (raw.get("options") or []) if str(o).strip()))[:16]
        if len(options) < 2:
            ftype, options = "string", []
    ref = slugify(raw.get("ref", ""), "") if ftype == "ref" else None
    if ftype == "ref" and not ref:
        ftype = "int"
    field = {
        "name": name, "label": str(raw.get("label") or labelize(name))[:60], "type": ftype,
        "required": bool(raw.get("required", False)), "unique": bool(raw.get("unique", False)),
        "searchable": bool(raw.get("searchable", False)) and ftype in ("string", "text", "email", "phone", "url", "enum"),
        "badge": ftype == "enum", "options": options, "default": _clean_default(ftype, raw.get("default"), options),
        "ref": ref, "cascade": bool(raw.get("cascade", False)) and ftype == "ref", "formula": None, "rollup": None,
    }
    if raw.get("formula") and ftype in NUMERIC_TYPES:
        field["formula"] = str(raw["formula"]).strip()
    roll = raw.get("rollup")
    if isinstance(roll, dict) and ftype in NUMERIC_TYPES:
        field["rollup"] = {"entity": slugify(roll.get("entity", ""), ""), "fk": slugify(roll.get("fk", ""), ""),
                           "field": slugify(roll.get("field", ""), "") or None, "agg": str(roll.get("agg", "sum")).lower()}
    taken.add(name)
    return field


def normalize_blueprint(raw: dict) -> dict:
    """Return a validated, repaired deep copy of ``raw`` or raise BlueprintError."""
    if not isinstance(raw, dict):
        raise BlueprintError("Blueprint must be an object.")
    raw = deepcopy(raw)
    name = str(raw.get("name") or "Generated App").strip()[:80] or "Generated App"
    rb = raw.get("brand") if isinstance(raw.get("brand"), dict) else {}
    bp: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "key": slugify(raw.get("key") or name, "app"), "name": name,
        "tagline": str(raw.get("tagline") or "")[:200],
        "brand": {"color": rb["color"] if HEX_RE.match(str(rb.get("color", ""))) else "#4f46e5", "icon": str(rb.get("icon", "layers")),
                  "currency": rb.get("currency") if rb.get("currency") in ("INR", "USD", "EUR", "GBP", "AED") else "INR"},
        "entities": [], "dashboard": {"kpis": [], "charts": [], "recent": []},
        "meta": {"domains": [str(d) for d in ((raw.get("meta") or {}).get("domains", []) if isinstance(raw.get("meta"), dict) else [])][:6]},
    }
    from ..designs import sanitize as _sanitize_design  # local import: designs has no dependency on this module
    _design = _sanitize_design(raw.get("design"))
    if _design:
        bp["design"] = _design
    rf = raw.get("features") if isinstance(raw.get("features"), dict) else {}
    bp["features"] = {k: bool(rf.get(k, d)) for k, d in (("scraper", True), ("export", True), ("import", True), ("audit", True))}
    raw_entities = raw.get("entities")
    if not isinstance(raw_entities, list) or not raw_entities:
        raise BlueprintError("Blueprint needs at least one entity.")
    seen: set[str] = set()
    for rent in raw_entities[:MAX_ENTITIES]:
        if not isinstance(rent, dict):
            continue
        key = slugify(rent.get("key") or rent.get("label") or "", "")
        if not key or key in seen or key in RESERVED_NAMES or key.startswith("app_") or key == "sqlite_sequence":
            continue
        taken: set[str] = set()
        fields = [nf for nf in (_normalize_field(rf, taken) for rf in (rent.get("fields") or [])[:MAX_FIELDS]) if nf]
        if not fields:
            fields = [_normalize_field({"name": "name", "type": "string", "required": True, "searchable": True}, taken)]
        bp["entities"].append({
            "key": key, "singular": str(rent.get("singular") or labelize(singularize(key)))[:60], "label": str(rent.get("label") or labelize(key))[:60],
            "icon": str(rent.get("icon") or "box")[:30], "group": str(rent.get("group") or "General")[:40], "title_field": str(rent.get("title_field") or ""),
            "fields": fields, "list": [str(x) for x in (rent.get("list") or [])], "kanban": rent.get("kanban") if isinstance(rent.get("kanban"), str) else None,
            "sort": str(rent.get("sort") or "-id"),
        })
        seen.add(key)
    if not bp["entities"]:
        raise BlueprintError("No valid entities found in blueprint.")
    by_key = {e["key"]: e for e in bp["entities"]}
    for e in bp["entities"]:
        fmap = {f["name"]: f for f in e["fields"]}
        for f in e["fields"]:
            if f["type"] == "ref" and f["ref"] not in by_key:
                f["type"], f["ref"], f["cascade"] = "int", None, False
        title = e["title_field"] if e["title_field"] in fmap and fmap[e["title_field"]]["type"] not in ("ref", "text") else ""
        if not title:
            for cand in ("name", "title", "subject", "code", "number"):
                if cand in fmap and fmap[cand]["type"] in ("string", "email", "enum", "int"):
                    title = cand
                    break
        if not title:
            title = next((f for f in e["fields"] if f["type"] in ("string", "email", "phone", "enum")), e["fields"][0])["name"]
        e["title_field"] = title
        cols = [c for c in e["list"] if c in fmap and fmap[c]["type"] != "text"]
        if not cols:
            cols = [title] + [f["name"] for f in e["fields"] if f["name"] != title and f["type"] != "text"][:5]
        e["list"] = list(dict.fromkeys(cols))[:8]
        if not any(f["searchable"] for f in e["fields"]):
            fmap[title]["searchable"] = fmap[title]["type"] in ("string", "email", "phone", "url", "enum")
        if e["kanban"] and not (e["kanban"] in fmap and fmap[e["kanban"]]["type"] == "enum"):
            e["kanban"] = None
        if e["sort"].lstrip("-") not in fmap and e["sort"].lstrip("-") not in ("id", "created_at", "updated_at"):
            e["sort"] = "-id"
    for e in bp["entities"]:
        fmap = {f["name"]: f for f in e["fields"]}
        for f in e["fields"]:
            if f["rollup"]:
                r = f["rollup"]
                child = by_key.get(r["entity"])
                ok = child is not None and r["agg"] in AGGS
                if ok:
                    cmap = {c["name"]: c for c in child["fields"]}
                    fk = cmap.get(r["fk"])
                    ok = bool(fk and fk["type"] == "ref" and fk["ref"] == e["key"])
                    if ok and r["agg"] != "count":
                        ok = bool(r["field"] and r["field"] in cmap and cmap[r["field"]]["type"] in NUMERIC_TYPES)
                    if ok and r["agg"] == "count":
                        r["field"] = None
                if not ok:
                    f["rollup"] = None
            if f["formula"]:
                try:
                    idents = formula_idents(f["formula"])
                    if any(i not in fmap or fmap[i]["type"] not in NUMERIC_TYPES or i == f["name"] for i in idents):
                        raise BlueprintError("bad reference")
                except BlueprintError:
                    f["formula"] = None
            if f["rollup"] and f["formula"]:
                f["formula"] = None

    def depends_on(src: str) -> set[str]:
        return {f["rollup"]["entity"] for f in by_key[src]["fields"] if f["rollup"]}

    for e in bp["entities"]:
        for f in e["fields"]:
            if not f["rollup"]:
                continue
            stack, visited, cyc = [f["rollup"]["entity"]], set(), False
            while stack:
                cur = stack.pop()
                if cur == e["key"]:
                    cyc = True
                    break
                if cur not in visited:
                    visited.add(cur)
                    stack.extend(depends_on(cur))
            if cyc:
                f["rollup"] = None
    for e in bp["entities"]:
        fmap = {f["name"]: f for f in e["fields"]}
        order = [f["name"] for f in e["fields"] if f["rollup"]]
        pending = [f["name"] for f in e["fields"] if f["formula"]]
        guard = 0
        while pending and guard < 50:
            guard += 1
            progressed = False
            for n in list(pending):
                if all(d in order for d in [i for i in formula_idents(fmap[n]["formula"]) if fmap[i]["formula"]]):
                    order.append(n)
                    pending.remove(n)
                    progressed = True
            if not progressed:
                for n in pending:
                    fmap[n]["formula"] = None
                break
        e["computed_order"] = order
        for f in e["fields"]:
            f["computed"] = f["name"] in order
            if f["computed"]:
                f["required"] = False
    raw_dash = raw.get("dashboard") if isinstance(raw.get("dashboard"), dict) else {}

    def field_of(ent, fname):
        e = by_key.get(ent)
        return None if not e else next((f for f in e["fields"] if f["name"] == fname), None)

    def clean_filter(ent, flt):
        out = {}
        if not isinstance(flt, dict):
            return out
        for fname, val in list(flt.items())[:4]:
            f = field_of(ent, fname)
            if not f or f["type"] not in ("enum", "bool", "ref", "string"):
                continue
            if isinstance(val, list):
                vals = [v for v in val if isinstance(v, (str, int, float, bool))][:12]
                if f["type"] == "enum":
                    vals = [v for v in vals if v in f["options"]]
                if vals:
                    out[fname] = vals
            elif isinstance(val, (str, int, float, bool)) and not (f["type"] == "enum" and val not in f["options"]):
                out[fname] = val
        return out

    for k in (raw_dash.get("kpis") or [])[:8]:
        if not isinstance(k, dict) or k.get("entity") not in by_key:
            continue
        agg = str(k.get("agg", "count")).lower()
        if agg not in AGGS:
            continue
        if agg != "count":
            f = field_of(k["entity"], k.get("field"))
            if not f or f["type"] not in NUMERIC_TYPES:
                continue
        bp["dashboard"]["kpis"].append({"label": str(k.get("label") or f"{by_key[k['entity']]['label']} {agg}")[:50], "entity": k["entity"], "agg": agg,
                                        "field": k.get("field") if agg != "count" else None, "filter": clean_filter(k["entity"], k.get("filter")),
                                        "format": k.get("format") if k.get("format") in ("number", "money", "percent") else "number"})
    for c in (raw_dash.get("charts") or [])[:6]:
        if not isinstance(c, dict) or c.get("entity") not in by_key:
            continue
        g = field_of(c["entity"], c.get("group_by"))
        if not g or g["type"] not in ("enum", "bool", "ref", "date", "datetime", "string"):
            continue
        agg = str(c.get("agg", "count")).lower()
        if agg not in AGGS:
            continue
        if agg != "count":
            f = field_of(c["entity"], c.get("field"))
            if not f or f["type"] not in NUMERIC_TYPES:
                continue
        ctype = c.get("type") if c.get("type") in CHART_TYPES else "bar"
        if g["type"] in ("date", "datetime") and ctype == "donut":
            ctype = "line"
        bp["dashboard"]["charts"].append({"title": str(c.get("title") or f"{by_key[c['entity']]['label']} by {g['label']}")[:60], "entity": c["entity"], "type": ctype,
                                          "group_by": g["name"], "bucket": "month" if g["type"] in ("date", "datetime") else None, "agg": agg,
                                          "field": c.get("field") if agg != "count" else None, "filter": clean_filter(c["entity"], c.get("filter"))})
    for r in (raw_dash.get("recent") or [])[:3]:
        if isinstance(r, dict) and r.get("entity") in by_key:
            bp["dashboard"]["recent"].append({"entity": r["entity"], "title": str(r.get("title") or f"Recent {by_key[r['entity']]['label'].lower()}")[:60],
                                              "limit": max(3, min(int(r.get("limit", 5) or 5), 10))})
    if not bp["dashboard"]["kpis"]:
        for e in bp["entities"][:4]:
            bp["dashboard"]["kpis"].append({"label": f"Total {e['label'].lower()}", "entity": e["key"], "agg": "count", "field": None, "filter": {}, "format": "number"})
    if not bp["dashboard"]["recent"]:
        for e in bp["entities"][:2]:
            bp["dashboard"]["recent"].append({"entity": e["key"], "title": f"Recent {e['label'].lower()}", "limit": 5})
    return bp
