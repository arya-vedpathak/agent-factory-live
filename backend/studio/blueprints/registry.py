"""Domain registry: keyword matching, merging of several domains, generic fallback, ops and summaries."""
from __future__ import annotations

import copy
import re

from .domains import DOMAIN_DEFS
from .dsl import C, E, K, R
from .schema import BlueprintError, normalize_blueprint, slugify

DOMAINS = DOMAIN_DEFS


def _score(text: str, d: dict) -> int:
    s = 0
    for kw in d["keywords"]:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text):
            s += 10 + len(kw.split())
    for kw in d.get("secondary", []):
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text):
            s += 3
    return s


def match_domains(prompt: str, limit: int = 3) -> list[tuple[str, int]]:
    text = (prompt or "").lower()
    scored = sorted(((k, _score(text, d)) for k, d in DOMAINS.items()), key=lambda x: -x[1])
    scored = [x for x in scored if x[1] > 0]
    if not scored:
        return []
    top = scored[0][1]
    return [x for x in scored if x[1] >= max(6, top * 0.4)][:limit]


def domain_catalog() -> list[dict]:
    return [{"key": k, "name": d["name"], "tagline": d["tagline"], "color": d["brand"]["color"], "icon": d["brand"]["icon"],
             "entities": [e["key"] for e in d["entities"]]} for k, d in DOMAINS.items()]


def _clone(d: dict) -> dict:
    return copy.deepcopy({k: d[k] for k in ("entities", "dashboard", "brand", "name", "tagline")})


# Modules that mean the same thing in different domain templates (merged into one when domains are combined).
EQUIVALENT = [{"items", "products"}, {"stock_moves", "stock_movements"}, {"tickets", "support_tickets"}, {"team_members", "employees", "staff"}]


FIELD_SYNONYMS = [{"cost_price", "unit_cost", "purchase_price"}, {"selling_price", "sale_price", "price", "unit_price", "mrp"}, {"stock", "stock_on_hand", "quantity_on_hand", "qty_on_hand"},
                  {"category", "category_id"}, {"supplier", "supplier_id", "vendor_id"}]


def _field_dup(name: str, have: set[str]) -> bool:
    return name in have or any(name in g and have & g for g in FIELD_SYNONYMS)


def _same(a: str, b: str) -> bool:
    return a == b or any(a in g and b in g for g in EQUIVALENT)


def merge_blueprints(keys: list[str], title: str | None = None) -> dict:
    """First domain is primary. Entities of later domains are added; an entity that duplicates an existing one
    (same key or an equivalent such as items/products) is folded into it: its extra fields are added and every
    reference and dashboard widget pointing at it is redirected, so the app has one Products module, not two."""
    base = _clone(DOMAINS[keys[0]])
    dash = base["dashboard"]
    names = [base["name"]]
    for k in keys[1:]:
        extra = _clone(DOMAINS[k])
        names.append(extra["name"])
        remap: dict[str, str] = {}
        for e in extra["entities"]:
            hit = next((b for b in base["entities"] if _same(b["key"], e["key"])), None)
            if hit:
                remap[e["key"]] = hit["key"]
        added = set()
        for e in extra["entities"]:
            for f in e["fields"]:
                if f.get("type") == "ref" and f.get("ref") in remap:
                    f["ref"] = remap[f["ref"]]
                if isinstance(f.get("rollup"), dict) and f["rollup"].get("entity") in remap:
                    f["rollup"]["entity"] = remap[f["rollup"]["entity"]]
            if e["key"] in remap:
                kept = next(b for b in base["entities"] if b["key"] == remap[e["key"]])
                have = {f["name"] for f in kept["fields"]}
                skipped = set()
                for f in e["fields"]:
                    formula_words = set(re.findall(r"[a-z_]+", str(f.get("formula") or "")))
                    if f.get("rollup") or _field_dup(f["name"], have) or (formula_words & skipped):
                        skipped.add(f["name"])
                        continue
                    kept["fields"].append(f)
                    have.add(f["name"])
                if e["key"] == "products" and kept.get("label", "").startswith("Products &"):
                    kept["label"] = "Products"
                continue
            base["entities"].append(e)
            added.add(e["key"])
        # roll-ups whose child now lives in the base (e.g. stock = sum of stock movements) are re-attached to the kept entity
        for e in extra["entities"]:
            if e["key"] in remap:
                kept = next(b for b in base["entities"] if b["key"] == remap[e["key"]])
                have = {f["name"] for f in kept["fields"]}
                for f in e["fields"]:
                    if f.get("rollup") and not _field_dup(f["name"], have) and any(x["key"] == f["rollup"]["entity"] for x in base["entities"]):
                        kept["fields"].append(f)
        for sect in ("kpis", "charts", "recent"):
            for item in extra["dashboard"][sect]:
                ent = remap.get(item["entity"], item["entity"])
                if (item["entity"] in added or item["entity"] in remap) and len(dash[sect]) < {"kpis": 6, "charts": 6, "recent": 3}[sect]:
                    if not any(d["entity"] == ent and d.get("title") == item.get("title") and d.get("label") == item.get("label") for d in dash[sect]):
                        dash[sect].append({**item, "entity": ent})
    base["name"] = title or " + ".join(names)
    base["tagline"] = DOMAINS[keys[0]]["tagline"]
    base["meta"] = {"domains": list(keys)}
    return base


def generic_blueprint(prompt: str, title: str | None = None) -> dict:
    name = title or (re.sub(r"\s+", " ", prompt).strip()[:40].title() or "Business App")
    return {"name": name, "tagline": "Records, workflow and reporting for your process.", "brand": {"color": "#2563eb", "icon": "layers"}, "meta": {"domains": []},
            "entities": [
                E("contacts", ["name:string*s", "email:email s", "phone:phone", "company:string", "status:enum(Active|Inactive)=Active", "notes:text"], group="Core", icon="users", list_cols=["name", "email", "company", "status"]),
                E("records", ["title:string*s", "contact_id:ref(contacts)", "category:enum(General|Important|Urgent)=General", "status:enum(New|In progress|Done)=New", "due_date:date", "amount:money", "description:text"], group="Core", icon="clipboard-list", kanban="status", list_cols=["title", "contact_id", "category", "status", "due_date", "amount"]),
                E("tasks", ["title:string*s", "record_id:ref(records)", "assignee:string", "status:enum(To do|Doing|Done)=To do", "due_date:date"], group="Core", icon="check-circle", kanban="status", list_cols=["title", "record_id", "assignee", "status", "due_date"]),
            ],
            "dashboard": {"kpis": [K("Contacts", "contacts"), K("Records", "records"), K("Open tasks", "tasks", "count", None, {"status": ["To do", "Doing"]}), K("Total amount", "records", "sum", "amount", {}, "money")],
                          "charts": [C("Records by status", "records", "status", "donut"), C("Tasks by status", "tasks", "status", "bar")],
                          "recent": [R("records", "Latest records")]}}


def build_from_domains(prompt: str, keys: list[str] | None = None, title: str | None = None) -> tuple[dict, list[str]]:
    if keys is None:
        keys = [k for k, _ in match_domains(prompt)]
    keys = [k for k in keys if k in DOMAINS]
    raw = merge_blueprints(keys, title) if keys else generic_blueprint(prompt, title)
    if title:
        raw["name"] = title
    return normalize_blueprint(raw), keys


def apply_ops(bp: dict, ops: list[dict]) -> dict:
    """Small, safe refinement operations an LLM (or user) may request. Result is re-normalized."""
    raw = copy.deepcopy(bp)
    ents = {e["key"]: e for e in raw["entities"]}
    for op in ops or []:
        kind = op.get("op")
        try:
            if kind == "add_field" and op.get("entity") in ents:
                from .dsl import F
                f = F(op["spec"]) if "spec" in op else op["field"]
                if f["name"] not in {x["name"] for x in ents[op["entity"]]["fields"]}:
                    ents[op["entity"]]["fields"].append(f)
            elif kind == "remove_field" and op.get("entity") in ents:
                ents[op["entity"]]["fields"] = [f for f in ents[op["entity"]]["fields"] if f["name"] != op.get("name")]
            elif kind == "add_entity" and op.get("key") and op["key"] not in ents:
                e = E(slugify(op["key"]), op.get("fields", ["name:string*s"]), group=op.get("group", "Custom"), icon=op.get("icon", "box"))
                raw["entities"].append(e)
                ents[e["key"]] = e
            elif kind == "remove_entity" and op.get("key") in ents:
                raw["entities"] = [e for e in raw["entities"] if e["key"] != op["key"]]
                ents.pop(op["key"])
            elif kind == "rename_app" and op.get("name"):
                raw["name"] = str(op["name"])[:60]
            elif kind == "set_color" and re.match(r"^#[0-9a-fA-F]{6}$", op.get("color", "")):
                raw.setdefault("brand", {})["color"] = op["color"]
            elif kind == "set_currency" and op.get("currency"):
                raw.setdefault("brand", {})["currency"] = op["currency"]
        except Exception:
            continue
    # drop dangling references so normalize does not fail
    keys = {e["key"] for e in raw["entities"]}
    for e in raw["entities"]:
        e["fields"] = [f for f in e["fields"] if not (f.get("type") == "ref" and f.get("ref") not in keys)]
    return normalize_blueprint(raw)


def summarize_blueprint(bp: dict) -> str:
    """Compact text form for LLM prompts / memory."""
    lines = [f"App: {bp.get('name')} (domains: {', '.join(bp.get('meta', {}).get('domains', [])) or 'generic'})"]
    for e in bp["entities"]:
        fs = []
        for f in e["fields"]:
            t = f["type"] + (f"->{f['ref']}" if f.get("ref") else "")
            fs.append(f"{f['name']}:{t}")
        lines.append(f"- {e['key']}: " + ", ".join(fs))
    return "\n".join(lines)
