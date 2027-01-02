"""One call that feeds the factory Overview, Analytics, Agent and Health screens with real numbers from the database."""
from __future__ import annotations

import json
import os
import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import STUDIO_VERSION, llm, pipeline, runner, team
from .emitters.assemble import ENGINE_DIR

OUTPUTS = Path(__file__).resolve().parents[1] / __import__("os").environ.get("FACTORY_OUTPUTS", "outputs")

# The factory's agents: what they do and which pipeline stage they own.
AGENTS = [
    {"key": "requirement", "name": "Requirement Analyst", "stage": "analyze", "role": "Reads the brief, detects the business domain, platform, currency and the features asked for.", "inputs": "Prompt, pinned preferences, similar projects", "outputs": "Requirement profile, matched domains"},
    {"key": "architect", "name": "Solution Architect", "stage": "architect", "role": "Designs the data model (modules, fields, formulas, roll-ups) and picks the best stack for the requirement.", "inputs": "Requirement profile", "outputs": "Blueprint, stack decision with reasons"},
    {"key": "designer", "name": "Design Agent", "stage": "architect", "role": "Chooses the look: preset style, or the colours, mode and menu layout measured from a reference image.", "inputs": "Style choice, reference image measurements", "outputs": "Theme (colours, layout, cards, fonts)"},
    {"key": "builder", "name": "Builder Agent", "stage": "build", "role": "Assembles the full project: API, auth, database, UI, scraper, Docker, CI, README and demo data.", "inputs": "Blueprint, stack decision, theme", "outputs": "Project files"},
    {"key": "integrator", "name": "Integration Manager", "stage": "integrate", "role": "Writes the project to the library, versions it, records memory and team ownership.", "inputs": "Project files", "outputs": "Saved project, version history, ZIP"},
    {"key": "tester", "name": "Quality Agent", "stage": "test", "role": "Parses every Python/JSON file, checks required files, Docker/CI, UI bundle and blueprint validity.", "inputs": "Project files", "outputs": "Check report"},
    {"key": "runner", "name": "Run & Verify Agent", "stage": "run", "role": "Starts the generated app on this machine and verifies health, login, every module, dashboard and CRUD.", "inputs": "Saved project", "outputs": "Running app, verification report"},
    {"key": "refiner", "name": "Refinement Agent", "stage": "refine", "role": "Turns change requests (“add a vendors module”) into blueprint edits and rebuilds a new version.", "inputs": "Instruction, current blueprint", "outputs": "New project version"},
]


def _conn():
    c = sqlite3.connect(team.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _ts(stamp: str | None) -> datetime | None:
    if not stamp:
        return None
    try:
        d = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return d if d.tzinfo else d.astimezone()
    except ValueError:
        return None


def _iso(d: datetime | None) -> str | None:
    return d.isoformat(timespec="seconds") if d else None


def build(user_id: int | None = None) -> dict:
    team._conn().close()  # make sure tables exist on a fresh database
    projects = team.team_projects(user_id)["projects"]
    now = datetime.now(timezone.utc)
    with _conn() as c:
        studio = {r["history_id"]: dict(r) for r in c.execute("SELECT history_id, project_id, name, platform, domains, decision, version, updated_at FROM studio_projects")}
        outcomes = {r["id"]: r["outcome"] for r in c.execute("SELECT id, outcome FROM project_memory")}
        acts = [dict(r) for r in c.execute("SELECT * FROM team_activity WHERE action NOT IN ('logged in') ORDER BY id DESC LIMIT 2000")]
        members = c.execute("SELECT COUNT(*) FROM team_users").fetchone()[0]
        versions = c.execute("SELECT COUNT(*) FROM studio_versions").fetchone()[0] if c.execute("SELECT name FROM sqlite_master WHERE name='studio_versions'").fetchone() else 0
    if user_id:
        acts = [a for a in acts if a["user_id"] == user_id]
    runs = {r["project_id"]: r for r in runner.list_runs()}
    active = pipeline.active_builds()

    checks_pass = checks_total = passed_projects = deliverables = 0
    by_domain, by_backend, by_platform, by_member, by_kind = Counter(), Counter(), Counter(), Counter(), Counter()
    last_act = {}
    for a in reversed(acts):
        if a.get("project_id"):
            last_act[a["project_id"]] = a
    rows = []
    for p in projects:
        o = {}
        try:
            o = json.loads(outcomes.get(p["history_id"]) or "{}")
        except ValueError:
            pass
        tests = (o.get("tests") or {}) if isinstance(o, dict) else {}
        checks_pass += int(tests.get("passed") or 0)
        checks_total += int(tests.get("passed") or 0) + int(tests.get("failed") or 0)
        ok = tests.get("status") == "passed"
        passed_projects += ok
        on_disk = bool(p.get("project_id")) and (OUTPUTS / p["project_id"]).is_dir()
        deliverables += on_disk
        s = studio.get(p["history_id"]) or {}
        backend = ""
        try:
            backend = (json.loads(s.get("decision") or "{}").get("generated") or {}).get("backend_key", "")
        except ValueError:
            pass
        for d in json.loads(s.get("domains") or "[]") if s else []:
            by_domain[d] += 1
        by_backend[{"fastapi": "Python · FastAPI", "express": "Node · Express"}.get(backend, "Starter template" if p["kind"] == "initiative" else "Other")] += 1
        if s.get("platform"):
            by_platform[s["platform"]] += 1
        by_member[p["created_by"]] += 1
        by_kind[p["kind"]] += 1
        run = runs.get(p.get("project_id")) or {}
        la = last_act.get(p.get("project_id")) or {}
        stage = {"generated": "Generated", "refined": "Refined", "edited": "Edited", "ran": "Running", "verified": "Verified", "downloaded": "Delivered"}.get(la.get("action"), "Generated")
        agent = {"Generated": "Builder Agent", "Refined": "Refinement Agent", "Edited": "Builder Agent", "Running": "Run & Verify Agent", "Verified": "Run & Verify Agent", "Delivered": "Integration Manager"}[stage]
        status = "Running" if run.get("status") in ("installing", "starting", "running") else ("Validated" if ok else "Needs review")
        updated = _ts(s.get("updated_at")) or _ts(la.get("created_at")) or _ts(p.get("created_at"))
        rows.append({**p, "version": s.get("version") or 1, "platform": s.get("platform") or ("script" if p["kind"] == "initiative" else ""), "backend": backend, "stage": stage, "agent": agent,
                     "status": status, "run_status": run.get("status"), "run_url": run.get("url"), "checks": f"{tests.get('passed', 0)}/{int(tests.get('passed') or 0) + int(tests.get('failed') or 0)}",
                     "on_disk": on_disk, "updated_at": _iso(updated)})
    rows.sort(key=lambda r: r["updated_at"] or "", reverse=True)

    # 14-day activity series
    days = [(now - timedelta(days=13 - i)).date() for i in range(14)]
    series = {k: [0] * 14 for k in ("generated", "refined", "runs", "downloads")}
    idx = {d: i for i, d in enumerate(days)}
    for a in acts:
        d = _ts(a["created_at"])
        if not d or d.date() not in idx:
            continue
        key = {"generated": "generated", "refined": "refined", "edited": "refined", "ran": "runs", "verified": "runs", "downloaded": "downloads"}.get(a["action"])
        if key:
            series[key][idx[d.date()]] += 1
    week_ago = now - timedelta(days=7)
    new_week = sum(1 for p in projects if (_ts(p.get("created_at")) or now - timedelta(days=99)) >= week_ago)

    # agents
    count = Counter(a["action"] for a in acts)
    last_by_action = {}
    for a in acts:
        last_by_action.setdefault(a["action"], a["created_at"])
    stages_now = {b["stage"] for b in active}
    running_apps = [r for r in runs.values() if r.get("status") in ("installing", "starting", "running")]
    agents = []
    for ag in AGENTS:
        if ag["key"] == "runner":
            n, last, busy = count["ran"] + count["verified"], last_by_action.get("ran") or last_by_action.get("verified"), bool(running_apps)
        elif ag["key"] == "refiner":
            n, last, busy = count["refined"], last_by_action.get("refined"), any(b["kind"] == "refine" for b in active)
        else:
            n = max(count["generated"] + count["refined"], len(projects) + max(0, versions - by_kind["studio"]))
            last, busy = last_by_action.get("generated") or (rows[0]["updated_at"] if rows else None), ag["stage"] in stages_now
        stage_order = pipeline.STAGES.index(ag["stage"]) if ag["stage"] in pipeline.STAGES else -1
        cur = max((pipeline.STAGES.index(b["stage"]) for b in active), default=-1)
        progress = 100 if (n and not busy) else (60 if busy else 0)
        status = "running" if busy else ("completed" if n else "idle")
        if active and stage_order >= 0 and not busy:
            status, progress = ("completed", 100) if stage_order < cur else ("queued", 0)
        agents.append({**ag, "runs": n, "last_run": _iso(_ts(last)), "status": status, "progress": progress,
                       "model": (llm.config()["model"] if ag["key"] in ("requirement", "architect", "refiner") else "deterministic")})

    ai = llm.status()
    return {
        "generated_at": _iso(now), "scope": "mine" if user_id else "team",
        "totals": {"projects": len(projects), "studio": by_kind["studio"], "initiatives": by_kind["initiative"], "new_this_week": new_week, "versions": versions,
                   "success_rate": round(100 * passed_projects / len(projects), 1) if projects else 0, "checks_passed": checks_pass, "checks_total": checks_total,
                   "check_rate": round(100 * checks_pass / checks_total, 1) if checks_total else 0, "deliverables": deliverables, "members": members,
                   "running_apps": len(running_apps), "active_builds": len(active), "agents": len(AGENTS), "agents_busy": sum(a["status"] == "running" for a in agents)},
        "active_builds": active, "stages": pipeline.STAGES, "agents": agents, "recent": rows[:50],
        "series": {"days": [d.isoformat() for d in days], **series},
        "breakdown": {"domains": by_domain.most_common(10), "backends": by_backend.most_common(), "platforms": by_platform.most_common(), "members": by_member.most_common(10)},
        "runs": list(runs.values()), "ai": ai,
        "system": {"studio_version": STUDIO_VERSION, "engine_built": (ENGINE_DIR / "engine.iife.js").exists(), "auth": team.auth_enabled(), "db_path": str(team.DB_PATH.name),
                   "outputs": len([d for d in OUTPUTS.iterdir() if d.is_dir() and not d.name.startswith("_")]) if OUTPUTS.exists() else 0,
                   "node": bool(__import__("shutil").which("node")), "live": bool(os.environ.get("VERCEL")), "python": __import__("sys").version.split()[0], "os": os.name},
    }
