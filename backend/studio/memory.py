"""Context memory for the Studio.

Three layers, all in the existing outputs/context_memory.db so the original History / Memory / Editor screens keep working:
  1. project_memory  (existing table) - every generated project, same contract as the classic factory.
  2. studio_projects / studio_versions - the blueprint, stack decision and every refinement of a project.
  3. studio_facts - standing preferences the user pins ("always INR", "prefer Node backend"); applied to every new build.
Retrieval is similarity based (token overlap on prompt + domains) and returns compact summaries, never whole projects."""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / __import__("os").environ.get("FACTORY_OUTPUTS", "outputs") / "context_memory.db"
_STOP = set("a an the and or for with to of in on build create make develop app application software system tool tools management my our need want me i we please".split())


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS project_memory (id TEXT PRIMARY KEY, project_name TEXT NOT NULL, prompt TEXT NOT NULL, requirements TEXT, plan TEXT, outcome TEXT, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS studio_projects (history_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, name TEXT, prompt TEXT, domains TEXT, platform TEXT,
        blueprint TEXT, decision TEXT, options TEXT, version INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT);
    CREATE TABLE IF NOT EXISTS studio_versions (id INTEGER PRIMARY KEY AUTOINCREMENT, history_id TEXT NOT NULL, version INTEGER NOT NULL, label TEXT, instruction TEXT, blueprint TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS studio_facts (id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL DEFAULT 'global', history_id TEXT, text TEXT NOT NULL, created_at TEXT);
    """)
    return c


def _now():
    return datetime.now().isoformat(timespec="seconds")


def tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in _STOP and len(w) > 2}


# ---------- facts (pinned context) ----------
def list_facts(history_id: str | None = None) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT id, scope, history_id, text, created_at FROM studio_facts WHERE scope='global' OR history_id=? ORDER BY id", (history_id,)).fetchall()
    return [dict(r) for r in rows]


def add_fact(text: str, scope: str = "global", history_id: str | None = None) -> dict:
    text = (text or "").strip()[:300]
    if len(text) < 3:
        raise ValueError("Fact is too short.")
    scope = "project" if scope == "project" and history_id else "global"
    with _conn() as c:
        cur = c.execute("INSERT INTO studio_facts (scope, history_id, text, created_at) VALUES (?,?,?,?)", (scope, history_id if scope == "project" else None, text, _now()))
    return {"id": cur.lastrowid, "scope": scope, "text": text}


def delete_fact(fact_id: int) -> bool:
    with _conn() as c:
        return c.execute("DELETE FROM studio_facts WHERE id=?", (fact_id,)).rowcount > 0


def preferences_from_facts(facts: list[dict]) -> dict:
    """Turn free-text facts into machine-usable defaults (everything else is passed to the LLM as plain context)."""
    prefs: dict = {}
    for f in facts:
        t = f["text"].lower()
        m = re.search(r"\b(inr|usd|eur|gbp|aed)\b", t)
        if m and ("currency" in t or "rupee" in t or "dollar" in t or "always" in t or "prefer" in t or "use" in t):
            prefs["currency"] = m.group(1).upper()
        if re.search(r"\b(rupee|rupees|₹)\b", t):
            prefs["currency"] = "INR"
        if re.search(r"\b(node|express|javascript backend)\b", t) and re.search(r"prefer|always|use", t):
            prefs["backend"] = "express"
        if re.search(r"\b(python|fastapi)\b", t) and re.search(r"prefer|always|use", t):
            prefs["backend"] = "fastapi"
        m = re.search(r"(#[0-9a-f]{6})\b", t)
        if m:
            prefs["color"] = m.group(1)
    return prefs


# ---------- retrieval ----------
def similar_projects(prompt: str, k: int = 3, exclude: str | None = None) -> list[dict]:
    want = tokens(prompt)
    if not want:
        return []
    with _conn() as c:
        rows = c.execute("""SELECT m.id, m.project_name, m.prompt, s.domains, s.blueprint, s.version FROM project_memory m
                            LEFT JOIN studio_projects s ON s.history_id = m.id ORDER BY m.rowid DESC LIMIT 200""").fetchall()
    scored = []
    for r in rows:
        if r["id"] == exclude:
            continue
        have = tokens(r["prompt"]) | tokens(r["project_name"]) | tokens(r["domains"] or "")
        inter = want & have
        if not inter:
            continue
        score = len(inter) / len(want | have)
        scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    out = []
    for score, r in scored[:k]:
        ents = []
        try:
            ents = [e["key"] for e in json.loads(r["blueprint"] or "{}").get("entities", [])]
        except ValueError:
            pass
        out.append({"history_id": r["id"], "name": r["project_name"], "prompt": (r["prompt"] or "")[:160], "domains": json.loads(r["domains"] or "[]") if r["domains"] else [],
                    "entities": ents[:12], "similarity": round(score, 2), "studio": r["blueprint"] is not None})
    return out


# ---------- persistence ----------
def save_build(*, history_id: str | None, prompt: str, bp: dict, decision: dict, domains: list[str], options: dict, build: dict, tests: dict, ai: dict, label: str, instruction: str | None) -> dict:
    features = [e["label"] for e in bp["entities"]]
    requirements = {"project_name": bp["name"], "requirements": prompt, "features": features, "summary": bp.get("tagline") or prompt, "ai_mode": "unsloth" if ai.get("used") else "fallback",
                    "studio": True, "domains": domains, "stack": decision["generated"]}
    plan = {"project_name": bp["name"], "features": features,
            "tasks": [f"Model {e['label']} ({len(e['fields'])} fields)" for e in bp["entities"]] + ["Generate API, UI, auth, tests, Docker and CI"],
            "architecture_notes": decision.get("notes", [])[:6] + [f"Backend: {decision['generated']['backend']}", f"Database: {decision['generated']['database']}"], "ai_mode": "unsloth" if ai.get("used") else "fallback"}
    outcome = {"build": build, "tests": tests}
    now = _now()
    with _conn() as c:
        if history_id is None:
            history_id = str(uuid.uuid4())
            c.execute("INSERT INTO project_memory (id, project_name, prompt, requirements, plan, outcome, created_at) VALUES (?,?,?,?,?,?,?)",
                      (history_id, bp["name"], prompt, json.dumps(requirements, default=str), json.dumps(plan, default=str), json.dumps(outcome, default=str), now))
            version = 1
            c.execute("INSERT INTO studio_projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (history_id, build["project_id"], bp["name"], prompt, json.dumps(domains), decision["platform"],
                                                                                         json.dumps(bp), json.dumps(decision), json.dumps(options), version, now, now))
        else:
            row = c.execute("SELECT version FROM studio_projects WHERE history_id=?", (history_id,)).fetchone()
            version = (row["version"] if row else 0) + 1
            c.execute("UPDATE project_memory SET project_name=?, requirements=?, plan=?, outcome=? WHERE id=?", (bp["name"], json.dumps(requirements, default=str), json.dumps(plan, default=str), json.dumps(outcome, default=str), history_id))
            c.execute("UPDATE studio_projects SET name=?, blueprint=?, decision=?, domains=?, version=?, updated_at=? WHERE history_id=?", (bp["name"], json.dumps(bp), json.dumps(decision), json.dumps(domains), version, now, history_id))
        c.execute("INSERT INTO studio_versions (history_id, version, label, instruction, blueprint, created_at) VALUES (?,?,?,?,?,?)", (history_id, version, label, instruction, json.dumps(bp), now))
    return {"history_id": history_id, "version": version}


def latest_history_for(project_id: str) -> str | None:
    """history_id of the most recently updated Studio project with this project_id."""
    with _conn() as c:
        row = c.execute("SELECT history_id FROM studio_projects WHERE project_id=? ORDER BY updated_at DESC LIMIT 1", (project_id,)).fetchone()
    return row[0] if row else None


def get_project(history_id: str) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM studio_projects WHERE history_id=?", (history_id,)).fetchone()
        if not r:
            return None
        vs = c.execute("SELECT version, label, instruction, created_at FROM studio_versions WHERE history_id=? ORDER BY version DESC", (history_id,)).fetchall()
    d = dict(r)
    for k in ("domains", "blueprint", "decision", "options"):
        d[k] = json.loads(d[k]) if d[k] else None
    d["versions"] = [dict(v) for v in vs]
    try:
        with _conn() as c:
            o = c.execute("SELECT outcome FROM project_memory WHERE id=?", (history_id,)).fetchone()
        outcome = json.loads(o["outcome"]) if o and o["outcome"] else {}
        d["tests"], d["build"] = outcome.get("tests"), outcome.get("build")
    except (ValueError, KeyError):
        pass
    return d


def get_version_blueprint(history_id: str, version: int) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT blueprint FROM studio_versions WHERE history_id=? AND version=?", (history_id, version)).fetchone()
    return json.loads(r["blueprint"]) if r else None


def list_projects(limit: int = 30) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT history_id, project_id, name, platform, domains, version, updated_at FROM studio_projects ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "domains": json.loads(r["domains"] or "[]")} for r in rows]
