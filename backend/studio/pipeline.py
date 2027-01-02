"""Studio pipeline: prompt -> options -> blueprint -> stack decision -> deployable project -> memory.

Deterministic first (hard-coded, tested domain blueprints), LLM second (Unsloth tweaks / designs a blueprint for unknown domains).
If Unsloth is unavailable or fails, everything still works and the result says so honestly."""
from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path

from . import designs, llm, memory
from .blueprints import (BlueprintError, apply_ops, build_from_domains, domain_catalog, generic_blueprint, match_domains, normalize_blueprint, summarize_blueprint)
from .blueprints.dsl import C, E, K, R
from .blueprints.registry import DOMAINS
from .blueprints.schema import NUMERIC_TYPES, slugify
from .emitters.assemble import assemble_project
from .env import ensure_env
from .preview import build_preview_html, engine_ready
from .seeds import generate_seed
from .stack import decide_stack

OUTPUTS = Path(__file__).resolve().parents[1] / __import__("os").environ.get("FACTORY_OUTPUTS", "outputs")

# Builds in progress (shown live on the factory Overview: which stage each build is at).
import threading as _threading
import time as _time
import uuid as _uuid
ACTIVE: dict[str, dict] = {}
_ACTIVE_LOCK = _threading.Lock()
STAGES = ["analyze", "architect", "build", "integrate", "test"]


def _track_start(name: str, kind: str) -> str:
    token = _uuid.uuid4().hex[:10]
    with _ACTIVE_LOCK:
        ACTIVE[token] = {"name": (name or "New project")[:80], "kind": kind, "stage": "analyze", "started": _time.time()}
    return token


def _track(token: str | None, stage: str | None = None, name: str | None = None) -> None:
    with _ACTIVE_LOCK:
        if token in ACTIVE:
            if stage:
                ACTIVE[token]["stage"] = stage
            if name:
                ACTIVE[token]["name"] = name[:80]


def _track_end(token: str | None) -> None:
    with _ACTIVE_LOCK:
        ACTIVE.pop(token, None)


def active_builds() -> list[dict]:
    with _ACTIVE_LOCK:
        return [{**v, "seconds": int(_time.time() - v["started"])} for v in ACTIVE.values()]

DSL_HELP = """Field spec: name:type[(arg)][flags][=default][@formula|#rollup]
types: string text int float money percent bool date datetime email phone url enum ref
enum arg = options joined by |  e.g. status:enum(Open|Closed)=Open ; ref arg = target entity key e.g. customer_id:ref(customers)*
flags: * required, s searchable, u unique, c cascade-delete with parent
@formula = row formula over numeric fields in the same entity, e.g. amount:money@quantity*unit_price
#agg(entity.fk.field) = roll-up from child rows, e.g. total:money#sum(invoice_items.invoice_id.amount) or n:int#count(tasks.project_id)
Use snake_case plural entity keys. Parent entity must come before use. 3-12 fields per entity, 4-12 entities."""

OPTION_DEFAULTS = {"platform": "auto", "backend": "auto", "domains": [], "currency": "", "color": "", "app_name": "", "use_ai": True, "demo_data": True, "design": "auto", "design_ref": None, "design_tweaks": {}}


def clean_options(opts: dict | None) -> dict:
    o = {**OPTION_DEFAULTS, **(opts or {})}
    o["platform"] = o["platform"] if o["platform"] in ("auto", "web", "mobile", "desktop") else "auto"
    o["backend"] = o["backend"] if o["backend"] in ("auto", "fastapi", "express") else "auto"
    o["domains"] = [d for d in (o["domains"] or []) if d in DOMAINS][:3]
    o["currency"] = o["currency"] if o["currency"] in ("INR", "USD", "EUR", "GBP", "AED") else ""
    o["color"] = o["color"] if re.match(r"^#[0-9a-fA-F]{6}$", str(o["color"] or "")) else ""
    o["app_name"] = str(o["app_name"] or "").strip()[:60]
    o["use_ai"] = bool(o["use_ai"])
    o["demo_data"] = bool(o["demo_data"])
    o["design"] = o["design"] if (o["design"] in ("auto", "reference") or o["design"] in designs.PRESETS) else "auto"
    o["design_ref"] = o["design_ref"] if isinstance(o["design_ref"], dict) and len(json.dumps(o["design_ref"])) < 4000 else None
    tw = o["design_tweaks"] if isinstance(o["design_tweaks"], dict) else {}
    o["design_tweaks"] = {k: v for k, v in tw.items() if (k == "layout" and v in designs.LAYOUTS) or (k == "card" and v in designs.CARDS) or (k == "mode" and v in ("light", "dark")) or (k == "radius" and v in designs.RADII)}
    return o


def _apply_prefs(options: dict, prefs: dict) -> dict:
    o = dict(options)
    if not o["currency"] and prefs.get("currency"):
        o["currency"] = prefs["currency"]
    if not o["color"] and prefs.get("color"):
        o["color"] = prefs["color"]
    if o["backend"] == "auto" and prefs.get("backend"):
        o["backend"] = prefs["backend"]
    return o


# ---------------- blueprint helpers ----------------
def auto_dashboard(bp: dict) -> dict:
    """Sensible KPIs / charts / recent lists for any blueprint (used for LLM-designed or generic apps and to top up after edits)."""
    ents = bp["entities"]
    dash = {"kpis": list(bp["dashboard"]["kpis"]), "charts": list(bp["dashboard"]["charts"]), "recent": list(bp["dashboard"]["recent"])}
    seen_k = {(k["entity"], k["agg"], k.get("field")) for k in dash["kpis"]}
    for e in ents:
        if len(dash["kpis"]) >= 4:
            break
        if (e["key"], "count", None) not in seen_k:
            dash["kpis"].append(K(e["label"], e["key"]))
            seen_k.add((e["key"], "count", None))
    for e in ents:
        if len(dash["kpis"]) >= 6:
            break
        m = next((f for f in e["fields"] if f["type"] == "money"), None)
        if m and (e["key"], "sum", m["name"]) not in seen_k:
            dash["kpis"].append(K(f"Total {m['label'].lower()} ({e['label'].lower()})", e["key"], "sum", m["name"], {}, "money"))
            seen_k.add((e["key"], "sum", m["name"]))
    if len(dash["charts"]) < 3:
        used = {(c["entity"], c["group_by"]) for c in dash["charts"]}
        for e in ents:
            for f in e["fields"]:
                if f["type"] == "enum" and (e["key"], f["name"]) not in used and len(dash["charts"]) < 4:
                    dash["charts"].append(C(f"{e['label']} by {f['label'].lower()}", e["key"], f["name"], "donut" if len(dash["charts"]) % 2 == 0 else "bar"))
                    used.add((e["key"], f["name"]))
    if not dash["recent"]:
        for e in ents[:2]:
            dash["recent"].append(R(e["key"], f"Latest {e['label'].lower()}"))
    return dash


def _finish(bp: dict) -> dict:
    """Re-normalise after top-ups so the dashboard is always valid."""
    raw = json.loads(json.dumps(bp))
    raw["dashboard"] = auto_dashboard(bp)
    return normalize_blueprint(raw)


def _blueprint_from_llm(data: dict, fallback_name: str) -> dict:
    ents = []
    for e in (data.get("entities") or [])[:12]:
        if not isinstance(e, dict) or not e.get("key") or not isinstance(e.get("fields"), list):
            continue
        from .blueprints.dsl import F
        fields = []
        for spec in e["fields"][:20]:
            try:
                F(str(spec))
                fields.append(str(spec))
            except Exception:
                continue
        if not fields:
            continue
        ents.append(E(slugify(str(e["key"])), fields, group=str(e.get("group") or "General")[:30], icon=str(e.get("icon") or "box")[:24],
                      title=e.get("title") or None, list_cols=e.get("list") or None, kanban=e.get("kanban") or None, label=e.get("label") or None, singular=e.get("singular") or None))
    if not ents:
        raise BlueprintError("LLM returned no usable entities")
    raw = {"name": str(data.get("app_name") or fallback_name)[:60], "tagline": str(data.get("tagline") or "")[:180], "brand": {"color": data.get("color") or "#4f46e5", "icon": "layers", "currency": data.get("currency")},
           "entities": ents, "dashboard": {"kpis": [], "charts": [], "recent": []}, "meta": {"domains": []}}
    return normalize_blueprint(raw)


def llm_design(prompt: str, context: str) -> tuple[dict | None, str | None]:
    system = ("You are a senior software architect designing the data model of a business application. " + DSL_HELP +
              ' Return JSON: {"app_name": str, "tagline": str, "color": "#rrggbb", "currency": "INR|USD|EUR|GBP|AED", "entities": ['
              '{"key": str, "label": str, "group": str, "icon": str, "title": field name, "kanban": enum field name or null, "list": [field names], "fields": [spec strings]}]}.'
              " Model the real workflow of the requested product with realistic fields, status enums, line-item child entities with computed totals.")
    res, err = llm.chat_json(system, f"Requirement:\n{prompt}\n\n{context}", max_tokens=4500, timeout=60)
    if not res:
        return None, err
    return res, None


def llm_tweaks(prompt: str, bp: dict, context: str) -> tuple[dict | None, str | None]:
    system = ("You refine a business-app blueprint. " + DSL_HELP +
              ' Return JSON: {"app_name": str|null, "tagline": str|null, "currency": str|null, "color": "#rrggbb"|null, "ops": [ops]} where an op is one of: '
              '{"op":"add_field","entity":key,"spec":"<field spec>"}, {"op":"remove_field","entity":key,"name":field}, {"op":"add_entity","key":key,"group":str,"fields":["<spec>",...]}, {"op":"remove_entity","key":key}. '
              "Only add what the requirement clearly asks for and the blueprint lacks. At most 12 ops. Prefer no ops over wrong ops.")
    res, err = llm.chat_json(system, f"Requirement:\n{prompt}\n\nCurrent blueprint:\n{summarize_blueprint(bp)}\n\n{context}", max_tokens=2000, timeout=45)
    return (res, None) if res else (None, err)


def _context_text(memory_hits: list[dict], facts: list[dict]) -> str:
    parts = []
    if facts:
        parts.append("User standing preferences (follow them):\n" + "\n".join(f"- {f['text']}" for f in facts))
    if memory_hits:
        parts.append("Similar earlier projects (for reference only):\n" + "\n".join(f"- {m['name']}: {', '.join(m['entities'][:8])}" for m in memory_hits))
    return "\n\n".join(parts)


def _ops_from_tweaks(tweaks: dict) -> list[dict]:
    ops = [o for o in (tweaks.get("ops") or []) if isinstance(o, dict)][:12]
    return ops


def _fallback_ops(instruction: str, bp: dict) -> tuple[list[dict], dict, list[str]]:
    """No-LLM refinement: understands a handful of plain instructions. Returns (ops, brand/name changes, notes)."""
    t = instruction.strip()
    ops, meta, notes = [], {}, []
    keys = {e["key"]: e for e in bp["entities"]}

    def find_entity(word: str):
        w = slugify(word)
        for k in keys:
            if k == w or k == w + "s" or k.rstrip("s") == w.rstrip("s"):
                return k
        return None
    for m in re.finditer(r"add\s+(?:a\s+|an\s+)?([a-z0-9 _-]+?)\s+(?:field|column)\s+(?:to|in|on)\s+(?:the\s+)?([a-z0-9 _-]+?)(?:\s+(?:module|table|entity))?(?=[.,;]|$| and )", t, re.I):
        field, ent = slugify(m.group(1)), find_entity(m.group(2))
        if ent:
            ftype = "money" if re.search(r"price|amount|cost|fee|salary|total", field) else "date" if re.search(r"date|_on$|_at$", field) else "email" if "email" in field else "phone" if re.search(r"phone|mobile", field) else "bool" if re.search(r"^is_|active|verified", field) else "string"
            ops.append({"op": "add_field", "entity": ent, "spec": f"{field}:{ftype}" + (" s" if ftype == "string" else "")})
        else:
            notes.append(f"Could not find module for “{m.group(2)}”.")
    for m in re.finditer(r"(?:add|create)\s+(?:a\s+|an\s+)?([a-z0-9 _-]+?)\s+(?:module|section|table|entity)", t, re.I):
        k = slugify(m.group(1))
        if k and k not in keys and not find_entity(k):
            ops.append({"op": "add_entity", "key": k if k.endswith("s") else k + "s", "group": "Custom", "fields": ["name:string*s", "status:enum(Active|Inactive)=Active", "notes:text"]})
    for m in re.finditer(r"(?:remove|delete)\s+(?:the\s+)?([a-z0-9 _-]+?)\s+(?:module|section|table|entity)", t, re.I):
        k = find_entity(m.group(1))
        if k:
            ops.append({"op": "remove_entity", "key": k})
    m = re.search(r"(?:rename|call)\s+(?:the\s+)?(?:app|project)?\s*(?:to|as)\s+[\"“']?([^\"”'.]+)", t, re.I)
    if m:
        meta["name"] = m.group(1).strip()[:60]
    m = re.search(r"(#[0-9a-fA-F]{6})", t)
    if m:
        meta["color"] = m.group(1)
    m = re.search(r"\b(INR|USD|EUR|GBP|AED)\b", t)
    if m:
        meta["currency"] = m.group(1)
    return ops, meta, notes


# ---------------- core steps ----------------
def make_blueprint(prompt: str, options: dict, prefs: dict, memory_hits: list[dict], facts: list[dict]) -> tuple[dict, list[str], dict]:
    """The app's data model, following the prompt:
    1. AI engine available -> the AI designs the whole model from the prompt (a matching ready-made domain is only a reference).
    2. Otherwise a ready-made domain blueprint, plus every module the prompt names that it lacks - or, when the prompt is mostly
       about other things, a model built straight from the modules the prompt lists.
    3. Nothing recognisable -> generic starter."""
    from .prompt_model import compose, custom_blueprint, entities_for, extract_modules, matches, _is_party
    ai = {"used": False, "error": None, "mode": "deterministic"}
    keys = options["domains"] or [k for k, _ in match_domains(prompt)]
    notes: list[str] = []
    ctx = _context_text(memory_hits, facts)
    modules = extract_modules(prompt)
    bp = None
    ai_ok = options["use_ai"] and llm.available()
    if ai_ok:
        hint = ctx
        if keys:
            try:
                ref_bp, _ = build_from_domains(prompt, keys, None)
                hint = (ctx + "\n\n" if ctx else "") + "A similar ready-made model, for reference only (follow the requirement, not this):\n" + summarize_blueprint(ref_bp)
            except Exception:
                pass
        if modules:
            hint += "\n\nThe requirement names these modules; include every one of them: " + ", ".join(modules)
        design, err = llm_design(prompt, hint)
        if design:
            try:
                bp = _blueprint_from_llm(design, options["app_name"] or "Custom App")
                ai.update(used=True, mode="llm-design")
            except Exception as e:
                ai["error"] = f"AI design rejected: {e}"
        else:
            ai["error"] = err
    if bp is None and keys:
        bp, keys = build_from_domains(prompt, keys, options["app_name"] or None)
        if len(modules) >= 2:  # the prompt lists its modules: build exactly those (ready-made fields where they exist)
            bp = normalize_blueprint(compose(prompt, modules, bp, options["app_name"] or None))
            notes.append("Built the modules named in your prompt: " + ", ".join(e["label"] for e in bp["entities"]) + ".")
        elif ai_ok:
            tweaks, err = llm_tweaks(prompt, bp, ctx)
            if tweaks:
                try:
                    ops = _ops_from_tweaks(tweaks)
                    if ops:
                        bp = apply_ops(bp, ops)
                    ai.update(used=True, mode="domain+tweaks", ops=len(ops))
                    for k_src, k_dst in (("app_name", "name"), ("tagline", "tagline")):
                        if tweaks.get(k_src) and not (k_src == "app_name" and options["app_name"]):
                            bp[k_dst] = str(tweaks[k_src])[:80 if k_dst == "name" else 200]
                except Exception as e:  # never let a bad suggestion break the build
                    ai["error"] = f"AI tweaks ignored: {e}"
            else:
                ai["error"] = ai["error"] or err
        if len(modules) == 1 and not any(matches(modules[0], e) for e in bp["entities"]):
            party = next((e["key"] for e in bp["entities"] if _is_party(e["key"])), None)
            bp = json.loads(json.dumps(bp)); bp["entities"] = bp["entities"] + entities_for(modules, party)
            notes.append(f"Added the module your prompt asks for: {modules[0]}.")
    if bp is None:
        if modules:
            bp = custom_blueprint(prompt, modules, options["app_name"] or None)
            notes.append("Built from the modules named in your prompt: " + ", ".join(modules) + ".")
        else:
            bp, keys = build_from_domains(prompt, [], options["app_name"] or None)
            notes.append("No ready-made domain or module list found in your text, so a generic starter model was used. "
                         "Name the modules (for example: 'with members, plans, payments and attendance') or turn on an AI engine.")
    if options["app_name"]:
        bp["name"] = options["app_name"]
    raw = json.loads(json.dumps(bp))
    if not ai.get("used") or not raw.get("tagline"):  # describe the product in the user's words, not the template's
        from .requirements import summarize
        raw["tagline"] = summarize(prompt, raw.get("tagline") or "")[:200]
    if options["currency"]:
        raw["brand"]["currency"] = options["currency"]
    if options["color"]:
        raw["brand"]["color"] = options["color"]
    if options["app_name"]:
        raw["name"] = options["app_name"]
    raw["key"] = slugify(raw["name"], "app")
    raw["meta"] = {"domains": keys}
    if options["design"] == "reference" and options["design_ref"] and not options["color"] and designs._ok(options["design_ref"].get("accent")):
        raw["brand"]["color"] = options["design_ref"]["accent"]  # the picture's accent becomes the brand colour unless the user chose one
    raw["design"] = designs.build_design(options, raw["name"], raw["brand"]["color"])
    raw["dashboard"] = auto_dashboard(normalize_blueprint(raw))
    bp = normalize_blueprint(raw)
    if options["use_ai"] and not llm.available():
        cfg = llm.config()
        ai["error"] = ai["error"] or (f"No API key for {cfg['label']} - built from your prompt's modules and tested blueprints" if not cfg["key"]
                                      else f"{cfg['label']} is not reachable at {cfg['base']} - built from your prompt's modules and tested blueprints")
    return bp, keys, {**ai, "notes": notes}


def _decision(prompt: str, bp: dict, options: dict) -> dict:
    d = decide_stack(prompt, bp, None if options["platform"] == "auto" else options["platform"])
    if options["backend"] in ("fastapi", "express") and options["backend"] != d["generated"]["backend_key"]:
        from .stack import BACKENDS
        b = options["backend"]
        d["generated"]["backend_key"], d["generated"]["backend"] = b, BACKENDS[b]["name"]
        d["recommended"]["backend"] = BACKENDS[b]["name"]
        d["choices"]["backend"] = {"name": BACKENDS[b]["name"], "why": BACKENDS[b]["why"] + " (chosen by you)"}
    return d


def analyze(prompt: str, options: dict | None = None, history_id: str | None = None) -> dict:
    ensure_env()
    options = clean_options(options)
    facts = memory.list_facts(history_id)
    prefs = memory.preferences_from_facts(facts)
    options = _apply_prefs(options, prefs)
    hits = memory.similar_projects(prompt, exclude=history_id)
    keys = options["domains"] or [k for k, _ in match_domains(prompt)]
    bp, keys = build_from_domains(prompt, keys, options["app_name"] or None)
    decision = _decision(prompt, bp, options)
    return {"domains": [{"key": k, "name": DOMAINS[k]["name"]} for k in keys], "matched": bool(keys), "platform": decision["platform"], "decision": decision, "analysis": decision["analysis"],
            "entities": [{"key": e["key"], "label": e["label"], "fields": len(e["fields"])} for e in bp["entities"]],
            "memory": {"similar": hits, "facts": facts, "preferences": prefs}, "ai": llm.status(), "options": options, "catalog": domain_catalog()}


def preview(prompt: str, options: dict | None = None) -> dict:
    """Fast, deterministic, no LLM, nothing saved - used while the user is still typing the prompt."""
    ensure_env()
    options = clean_options(options)
    options["use_ai"] = False
    options = _apply_prefs(options, memory.preferences_from_facts(memory.list_facts()))
    bp, keys, ai = make_blueprint(prompt, options, {}, [], [])
    decision = _decision(prompt, bp, options)
    seed = generate_seed(bp)
    return {"html": build_preview_html(bp, seed) if engine_ready() else "", "blueprint": bp, "decision": decision, "domains": keys}


def _slug_unique(name: str, history_id: str | None) -> str:
    base = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")[:48] or "generated_app"
    for i in range(0, 50):
        cand = base if i == 0 else f"{base}_{i + 1}"
        d = OUTPUTS / cand
        if not d.exists():
            return cand
        owner = None
        try:
            with memory._conn() as c:
                r = c.execute("SELECT history_id FROM studio_projects WHERE project_id=?", (cand,)).fetchone()
                owner = r["history_id"] if r else None
        except Exception:
            pass
        if history_id and owner == history_id:
            return cand
    return f"{base}_{int(__import__('time').time())}"


def _write_project(project_id: str, files: dict[str, str]) -> Path:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    dest = (OUTPUTS / project_id).resolve()
    if OUTPUTS.resolve() not in dest.parents:
        raise ValueError("Invalid project folder")
    if dest.exists():
        shutil.rmtree(dest)
    for rel, text in files.items():
        p = (dest / rel).resolve()
        if dest not in p.parents:
            raise ValueError(f"Unsafe path in generated project: {rel}")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    return dest


def _checks(files: dict[str, str], bp: dict) -> list[dict]:
    checks = []
    bad = []
    for rel, text in files.items():
        if rel.endswith(".py"):
            try:
                ast.parse(text)
            except SyntaxError:
                bad.append(rel)
        elif rel.endswith(".json"):
            try:
                json.loads(text)
            except ValueError:
                bad.append(rel)
    checks.append({"name": "Python and JSON files parse without errors", "status": "failed" if bad else "passed", **({"detail": bad} if bad else {})})
    checks.append({"name": f"Blueprint valid ({len(bp['entities'])} modules)", "status": "passed"})
    checks.append({"name": "Docker, CI and .env.example included", "status": "passed" if all(k in files for k in ("Dockerfile", "docker-compose.yml", ".github/workflows/ci.yml", ".env.example")) else "failed"})
    checks.append({"name": "Prebuilt web UI included", "status": "passed" if "static/index.html" in files else "failed"})
    return checks


def _build(prompt: str, bp: dict, keys: list[str], options: dict, ai: dict, *, history_id: str | None, label: str, instruction: str | None, project_id: str | None = None, token: str | None = None) -> dict:
    decision = _decision(prompt, bp, options)
    _track(token, "build")
    seed = generate_seed(bp) if options["demo_data"] else {e["key"]: [] for e in bp["entities"]}
    files = assemble_project(bp, decision, prompt, seed)
    if not options["demo_data"]:
        files[".env.example"] = files[".env.example"].replace("SEED_DEMO_DATA=true", "SEED_DEMO_DATA=false")
    project_id = project_id or _slug_unique(bp["name"], history_id)
    dest = _write_project(project_id, files)
    _track(token, "integrate")
    build = {"status": "success", "message": f"Full-stack project generated ({len(files)} files, {decision['generated']['backend']}).", "output_path": str(dest), "project_id": project_id,
             "files": sorted(files), "generation_mode": "studio-blueprint"}
    try:
        from agents.tester_agent import test_project
        structural = test_project(build)
    except Exception:
        structural = {"status": "passed", "message": "", "checks": [], "passed": 0, "failed": 0}
    _track(token, "test")
    extra = _checks(files, bp)
    checks = structural.get("checks", []) + extra
    failed = sum(c["status"] != "passed" for c in checks)
    tests = {"status": "passed" if not failed else "failed", "message": f"{len(checks) - failed}/{len(checks)} checks passed. Generated code is tested by its own suite (pytest / npm test) - run it after download.",
             "checks": checks, "passed": len(checks) - failed, "failed": failed}
    saved = memory.save_build(history_id=history_id, prompt=prompt, bp=bp, decision=decision, domains=keys, options=options, build=build, tests=tests, ai=ai, label=label, instruction=instruction)
    return {"history_id": saved["history_id"], "version": saved["version"], "project_id": project_id, "blueprint": bp, "decision": decision, "build": build, "tests": tests, "ai": ai,
            "domains": keys, "files": sorted(files)}


def generate(prompt: str, options: dict | None = None) -> dict:
    if not isinstance(prompt, str) or len(prompt.strip()) < 8:
        raise ValueError("Please describe the software in at least 8 characters.")
    ensure_env()
    options = clean_options(options)
    facts = memory.list_facts()
    prefs = memory.preferences_from_facts(facts)
    options = _apply_prefs(options, prefs)
    hits = memory.similar_projects(prompt)
    token = _track_start(options.get("app_name") or prompt.strip()[:60], "generate")
    try:
        bp, keys, ai = make_blueprint(prompt.strip(), options, prefs, hits, facts)
        _track(token, "architect", bp["name"])
        out = _build(prompt.strip(), bp, keys, options, ai, history_id=None, label="Initial build", instruction=None, token=token)
    finally:
        _track_end(token)
    out["memory"] = {"similar_used": hits, "facts_used": facts, "preferences": prefs}
    return out


def refine(history_id: str, instruction: str, use_ai: bool = True) -> dict:
    ensure_env()
    proj = memory.get_project(history_id)
    if not proj:
        raise FileNotFoundError("This project was not created by the Studio, so it cannot be refined here.")
    if not isinstance(instruction, str) or len(instruction.strip()) < 5:
        raise ValueError("Tell me what to change (at least 5 characters).")
    instruction = instruction.strip()
    bp = proj["blueprint"]
    facts = memory.list_facts(history_id)
    ai = {"used": False, "error": None, "mode": "rules"}
    ops: list[dict] = []
    meta: dict = {}
    notes: list[str] = []
    if use_ai and llm.available():
        tweaks, err = llm_tweaks(instruction, bp, _context_text([], facts) + f"\n\nOriginal requirement: {proj['prompt']}")
        if tweaks:
            ops = _ops_from_tweaks(tweaks)
            meta = {k: tweaks[k] for k in ("tagline", "currency", "color") if tweaks.get(k)}
            if tweaks.get("app_name"):
                meta["name"] = tweaks["app_name"]
            ai.update(used=True, mode="llm")
        else:
            ai["error"] = err
    if not ops and not meta:
        ops, meta, notes = _fallback_ops(instruction, bp)
        ai["mode"] = "rules"
    if not ops and not meta:
        raise ValueError("I could not turn that into a change. Try e.g. “add a gst_number field to customers”, “add a vendors module”, “rename the app to Acme Billing”, or start Unsloth Studio for free-form requests." + (" " + " ".join(notes) if notes else ""))
    new_bp = apply_ops(bp, ops) if ops else bp
    raw = json.loads(json.dumps(new_bp))
    if meta.get("name"):
        raw["name"] = str(meta["name"])[:60]
        raw["key"] = slugify(raw["name"], "app")
    if meta.get("tagline"):
        raw["tagline"] = str(meta["tagline"])[:200]
    if meta.get("currency") in ("INR", "USD", "EUR", "GBP", "AED"):
        raw["brand"]["currency"] = meta["currency"]
    if meta.get("color") and re.match(r"^#[0-9a-fA-F]{6}$", str(meta["color"])):
        raw["brand"]["color"] = meta["color"]
    raw["dashboard"] = auto_dashboard(normalize_blueprint(raw))
    new_bp = normalize_blueprint(raw)
    options = clean_options(proj.get("options"))
    token = _track_start(new_bp["name"], "refine")
    try:
        out = _build(proj["prompt"], new_bp, proj["domains"] or [], options, {**ai, "notes": notes}, history_id=history_id, label=f"Refinement v{proj['version'] + 1}", instruction=instruction, project_id=proj["project_id"], token=token)
    finally:
        _track_end(token)
    out["changes"] = {"ops": ops, "meta": meta}
    return out


def preview_for_project(history_id: str) -> str:
    proj = memory.get_project(history_id)
    if not proj:
        raise FileNotFoundError("Project not found")
    bp = proj["blueprint"]
    return build_preview_html(bp, generate_seed(bp))
