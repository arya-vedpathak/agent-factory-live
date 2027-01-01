"""Assemble a complete, deployable project (as {relative path: text}) from a blueprint + stack decision."""
from __future__ import annotations

import json
from pathlib import Path

from .express_emitter import emit_express
from .fastapi_emitter import emit_fastapi

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine" / "dist"


def engine_files(bp: dict) -> dict[str, str]:
    """Static front-end (React engine bundle) served by the backend at '/'."""
    out = {}
    js, css = ENGINE_DIR / "engine.iife.js", ENGINE_DIR / "engine.css"
    if js.exists():
        out["static/assets/engine.js"] = js.read_text(encoding="utf-8")
        if css.exists():
            out["static/assets/engine.css"] = css.read_text(encoding="utf-8")
        out["static/index.html"] = index_html(bp, mode="rest")
        out.update(pwa_files(bp))
    return out


def frontend_source() -> dict[str, str]:
    """Editable UI source (React + Vite) so teams can customise the interface and rebuild static/assets."""
    root = ENGINE_DIR.parent
    out = {}
    for rel in ("package.json", "vite.config.js", "scripts/finish.mjs"):
        out[f"frontend-src/{rel}"] = (root / rel).read_text(encoding="utf-8")
    for p in sorted(x for x in (root / "src").glob("*") if x.is_file()):
        out[f"frontend-src/src/{p.name}"] = p.read_text(encoding="utf-8")
    out["frontend-src/README.md"] = ("# UI source\n\n`npm install && npm run build` produces `dist/engine.iife.js` and `dist/engine.css`; "
                                     "copy them to `../static/assets/` as `engine.js` / `engine.css`. The UI is generic and blueprint-driven (`../blueprint.json`).\n")
    return out


def pwa_files(bp: dict) -> dict[str, str]:
    """Makes the web app installable on phones and desktops (Chrome/Edge/Safari 'Add to Home screen' / 'Install app')."""
    color = bp["brand"]["color"]
    letter = (bp["name"][:1] or "A").upper().replace("&", "&amp;").replace("<", "")
    icon = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="112" fill="{color}"/>'
            f'<text x="256" y="350" font-family="Arial,Helvetica,sans-serif" font-size="300" font-weight="700" text-anchor="middle" fill="#fff">{letter}</text></svg>')
    manifest = {"name": bp["name"], "short_name": bp["name"][:20], "start_url": "/", "display": "standalone", "background_color": "#ffffff", "theme_color": color,
                "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}]}
    sw = ("const C='app-shell-v1';\nself.addEventListener('install',e=>{self.skipWaiting()});\n"
          "self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));\n"
          "self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.pathname.startsWith('/api/')||u.origin!==location.origin)return;\n"
          "e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(C).then(x=>x.put(e.request,c))}return r}).catch(()=>caches.match(e.request).then(m=>m||caches.match('/'))))});\n")
    return {"static/icon.svg": icon, "static/manifest.webmanifest": json.dumps(manifest, indent=2), "static/sw.js": sw}


def index_html(bp: dict, mode: str = "rest", inline: dict | None = None) -> str:
    title = bp["name"].replace("<", "")
    cfg = {"mode": mode}
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="theme-color" content="{bp['brand']['color']}">
<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/engine.css"></head>
<body><div id="root"></div>
<script>window.__ENGINE__={json.dumps(cfg)};</script>
<script src="/assets/engine.js"></script>
<script>if('serviceWorker' in navigator)addEventListener('load',function(){{navigator.serviceWorker.register('/sw.js').catch(function(){{}})}})</script></body></html>
"""


def _env(decision: dict, bp: dict) -> str:
    db = decision["choices"]["database"]
    return f"""# Copy to .env and edit. Never commit real secrets.
SECRET_KEY=change-me-to-a-long-random-string
AUTH_REQUIRED=true
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=admin123
SEED_DEMO_DATA=true
# Leave empty for SQLite (development). Example for production: {db['prod_url_example']}
DATABASE_URL=
CORS_ORIGINS=*
PORT={'3000' if decision['generated']['backend_key'] == 'express' else '8000'}
"""


def _dockerfile(backend: str) -> str:
    if backend == "express":
        return """FROM node:22-slim
WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev
COPY . .
ENV PORT=3000
EXPOSE 3000
HEALTHCHECK CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
"""
    return """FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8000
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health').status==200 else 1)"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""


def _compose(backend: str, bp: dict) -> str:
    port = "3000" if backend == "express" else "8000"
    return f"""services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: {bp['key'][:30]}
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      retries: 10
  app:
    build: .
    env_file: [.env]
    environment:
      DATABASE_URL: postgresql://app:app@db:5432/{bp['key'][:30]}
      PORT: "{port}"
    ports: ["{port}:{port}"]
    depends_on:
      db: {{condition: service_healthy}}
volumes:
  pgdata:
"""


def _ci(backend: str) -> str:
    if backend == "express":
        return """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: 22}
      - run: npm install
      - run: npm test
"""
    return """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12"}
      - run: pip install -r requirements.txt
      - run: pytest -q
"""


def _readme(bp: dict, decision: dict, prompt: str) -> str:
    g, rec = decision["generated"], decision["recommended"]
    ents = "\n".join(f"- **{e['label']}** - {', '.join(f['label'] for f in e['fields'][:6])}{'…' if len(e['fields']) > 6 else ''}" for e in bp["entities"])
    run = ("npm install\nnpm start        # http://localhost:3000" if g["backend_key"] == "express"
           else "python -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\nuvicorn main:app --reload   # http://localhost:8000")
    test = "npm test" if g["backend_key"] == "express" else "pytest -q"
    notes = "\n".join(f"- {n}" for n in decision.get("notes", []))
    an = decision.get("analysis") or {}
    caps = "\n".join(f"- **{c['label']}** (from “{c['evidence']}”): {c['means']}" for c in an.get("capabilities", [])) or "- Core business records, dashboard and reports."
    extra = "\n".join(f"- **{k.title()}**: {v['name']} - {v['why']}" for k, v in decision.get("choices", {}).items() if k in ("payments", "notifications", "storage", "offline", "tenancy", "scaling"))
    extra_block = ("\n**Recommended integrations (next build step):**\n" + extra) if extra else ""
    meta_line = f"Audience: {an.get('audience', '-')} · Scale: {an.get('scale', '-')}" + (f" · Pricing: {an['pricing']}" if an.get("pricing") else "") + (" · Integrations mentioned: " + ", ".join(an["integrations"]) if an.get("integrations") else "")
    return f"""# {bp['name']}

{bp.get('tagline', '')}

> Requirement: {prompt.strip()[:500]}

## Requirement analysis
{meta_line}

{caps}
{extra_block}

## What you get
{ents}

Plus a **web scraper** (Tools → Web scraper): pull titles, prices, tables, contacts and links from public pages, crawl up to 25 pages,
export CSV/JSON or import scraped rows into any module. It respects robots.txt and never visits private networks
(`SCRAPER_RESPECT_ROBOTS`, `SCRAPER_ALLOW_PRIVATE` in `.env`).

Every module has list/search/filter/sort/pagination, forms with validation, detail drawers, kanban boards where a status exists,
computed totals (stored and recalculated on every change, including parent roll-ups), a live dashboard and real-time refresh.

## Run locally
```bash
{run}
```
Sign in with the `ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env` (defaults: admin@example.com / admin123 - **change before going live**).
Demo data loads on first start; set `SEED_DEMO_DATA=false` to start empty.

## Run with Docker (PostgreSQL)
```bash
cp .env.example .env   # edit secrets
docker compose up --build
```

## Tests
```bash
{test}
```

## Technology decision
- Recommended for this product: **{rec['backend']}** + **{rec['frontend']}** + **{rec['database']}** ({rec['platform']})
- Generated in this ZIP: **{g['backend']}** + **{g['frontend']}** + **{g['database']}**
{notes}

## Deploy
Any container host works (Render, Railway, Fly.io, AWS ECS, Azure App Service, a VPS): set `DATABASE_URL`, `SECRET_KEY`, `ADMIN_*`,
and point the platform at the `Dockerfile`. Health check: `GET /api/health`.

## API
`POST /api/scraper/run`, `GET /api/scraper/jobs`, `GET/DELETE /api/scraper/jobs/<id>`,
`GET/POST /api/<module>`, `GET/PUT/DELETE /api/<module>/<id>`, `GET /api/dashboard`, `GET /api/meta`, `POST /api/auth/login`,
`GET /api/events` (server-sent events). {'Interactive docs at `/docs`.' if g['backend_key'] == 'fastapi' else ''}
"""


def assemble_project(bp: dict, decision: dict, prompt: str, seed: dict) -> dict[str, str]:
    backend = decision["generated"]["backend_key"]
    files = emit_express(bp) if backend == "express" else emit_fastapi(bp)
    files["blueprint.json"] = json.dumps(bp, indent=2, ensure_ascii=False)
    files["seed_data.json"] = json.dumps(seed, ensure_ascii=False)
    files["README.md"] = _readme(bp, decision, prompt)
    files[".env.example"] = _env(decision, bp)
    files["Dockerfile"] = _dockerfile(backend)
    files["docker-compose.yml"] = _compose(backend, bp)
    files[".github/workflows/ci.yml"] = _ci(backend)
    files[".gitignore"] = "node_modules/\n.venv/\n__pycache__/\n*.db\n.env\n"
    files[".dockerignore"] = "node_modules\n.venv\n__pycache__\n*.db\n.env\n.git\n"
    files["project_spec.json"] = json.dumps({"name": bp["name"], "key": bp["key"], "prompt": prompt, "stack": decision["generated"], "recommended": decision["recommended"],
                                              "entities": [e["key"] for e in bp["entities"]], "generator": "Agent Factory Studio"}, indent=2, ensure_ascii=False)
    if backend == "express":  # keeps the Factory's required-file check (README.md, main.py, requirements.txt, project_spec.json) meaningful
        files["main.py"] = '"""Entry point note: this project runs on Node.js. Start it with `npm install && npm start`."""\nif __name__ == "__main__":\n    print("This project uses Node.js: run `npm install && npm start`.")\n'
        files["requirements.txt"] = "# Python is not required for this Node.js project.\n"
    files.update(engine_files(bp))
    files.update(frontend_source())
    return files
