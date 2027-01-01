# Agent Factory Studio — guide

## What's new in this version
**Factory UI (Parivestra design).** Dark professional shell with Workspace · AI Ecosystem · Outputs · Insights. Every menu item is a working page:
Overview (project-creation bar → Start Building, live KPIs, workflow canvas, agent grid, 14-day activity, recent projects), Studio (embedded),
Initiatives, Memory Context (search + voice, pinned preferences, recall test), Agent Registry, Agent Monitoring (AI test, live builds, running apps,
logs, stop), Workflow Orchestration (live stages + last build trace), Agent Activity, Deliverables, Project Library (filters, run, edit, ZIP, delete),
Documentation, Analytics, Execution History (CSV export), System Health, Settings (account, team, build defaults, AI engine). The top bar has
the Team/My-work switch, global search (Ctrl K), notifications and running apps. All numbers come from `GET /api/studio/overview`.

**Reference image fixed.** The analyser now merges near-identical colours, tells page background from card colour, measures text colour and
detects subtle sidebars. A dark dashboard screenshot now produces a dark app with the same background, cards, accent and chart palette.

**Generated apps look and work like market products.** New UI engine: collapsible sidebar with icons, command palette (Ctrl K), light/dark
switch, notifications, greeting dashboard with KPI cards, area/donut/bar charts and live feed; module pages with status chips, search,
filters, column chooser, bulk select/delete/export, CSV import with column mapping, CSV export, kanban, slide-over forms with sections and
validation, record view with Related / Activity tabs, duplicate, toasts and confirm dialogs, mobile layout. Every button, input, table, badge,
chart and the login page follow the project's theme. Demo data is module-aware (products get product names, categories get categories…).

**Web scraper in every generated app** (Tools → Web scraper): page or crawl (up to 25 pages), title/SEO tags, headings, links, tables,
emails, phones, images, JSON-LD and custom CSS-selector fields; export JSON/CSV or import scraped tables into any module; shared history.
Respects robots.txt and refuses private networks (`SCRAPER_RESPECT_ROBOTS`, `SCRAPER_ALLOW_PRIVATE`). FastAPI uses httpx + BeautifulSoup,
Express uses fetch + cheerio.

**Requirement analysis → tech choice.** Each brief is analysed for payments, subscriptions, GST, inventory, booking, realtime, notifications,
offline, phone app, tenants, roles, reports, AI, scraping, uploads, maps, e-commerce, languages; named integrations (Razorpay, Supabase,
WhatsApp, Play Store…), audience, scale, pricing and compliance. The stack decision explains every choice from that analysis (e.g. Supabase →
DATABASE_URL, Razorpay Subscriptions, PWA → Trusted Web Activity for Play Store). Shown in Studio (Detected chips, Stack tab) and the README.
Combining domains now merges equivalent modules (e.g. Billing items + Inventory products → one Products module).

**Reliability.** Builds no longer wait on an offline Unsloth server (2.5 s reachability check, then tested blueprints). `pytest` runs only the
factory tests and never writes to your real database or outputs. The classic generator creates its own table on a fresh install.

**Security.** `backend/.env` and `outputs/.team_secret` are not included in this ZIP. Copy your `.env` back (see `.env.example`); a new
team secret is created automatically, so everyone signs in once again. If an older ZIP with your key was shared, rotate the Unsloth key.


Studio is an additive layer on top of your existing Agent Factory. Nothing of the old flow was removed; History, Memory Context,
Editor and Download keep working and also work for Studio projects.

## Run it
```bash
# backend (from backend/)
pip install -r requirements.txt
uvicorn app:app --reload --port 8000

# frontend (from frontend/)
npm install
npm run dev            # http://localhost:5173  -> click "Studio" in the sidebar
```
Studio needs no extra Python packages. The prebuilt React engine is already in `backend/studio/engine/dist`
(rebuild with `cd backend/studio/engine && npm install && npm run build`).

## What it does
1. You describe the software and (optionally) set options: target (web / mobile PWA / desktop PWA), backend (auto / Python / Node), currency, colour, name, AI on/off, demo data, domain templates.
2. A live, clickable **Preview** appears as you type (Desktop, Tablet, Phone, Desktop-app frames). It runs fully in the browser with demo data.
3. **Generate** writes a complete project into `backend/outputs/<project>` and registers it in History. **Code** tab browses every file; **Stack** explains the technology decision; **Checks** shows validation.
4. **Download ZIP** gives a deployable project: API (FastAPI or Express), login (JWT), database (SQLite → PostgreSQL), web UI (prebuilt, installable as PWA), live updates, tests, Dockerfile, docker-compose, GitHub Actions CI, `.env.example`, README.
5. **Refine** (“add a gst_number field to customers”, “add a vendors module”, “rename the app to …”) creates a new version of the same project.

## Built-in domains (hard-coded, tested)
CRM · Billing & Invoicing · ERP · LMS · SaaS Admin · Real Estate · HR · Inventory & Retail · Helpdesk · Project Management · Clinic/Hospital · School · E-commerce · Hotel · **Landing Page & Conversion Optimization Engine**.
Up to three can be combined ("CRM with billing"). Anything else is designed by Unsloth (needs Unsloth Studio running); without it a generic starter model is used and Studio says so.
Every domain was generated for both backends and their own test suites passed (28/28 at build time; 15 domains now).

## Context memory (how it works)
All in `backend/outputs/context_memory.db`:
* **project_memory** (existing) — every project, same format as before, so History/Editor/Download keep working.
* **studio_projects / studio_versions** — blueprint, stack decision, options and every refinement version.
* **studio_facts** — preferences you pin in Studio ("Always use INR", "Prefer Node backend", "#0f766e" brand colour). They apply to every new build (global) or one project.
* **Retrieval** — when you type a requirement, similar earlier projects are found by word overlap and shown under “Related earlier projects”; their module names (not whole projects) go into the AI prompt as context. Refinements send the current blueprint summary, not the whole code, so the context stays small and fast.

## AI model (Unsloth)
Groq is no longer used. Studio and the Initiatives agents call **Unsloth Studio** (OpenAI-compatible API) with the model `gemma-4-E2B-it-GGUF`.
Settings live in `backend/.env`:
```
UNSLOTH_API_KEY=sk-unsloth-...
UNSLOTH_BASE_URL=http://localhost:8888/v1     # where `unsloth studio` listens; change host/port if different
UNSLOTH_MODEL=gemma-4-E2B-it-GGUF
```
Start Unsloth Studio on the same machine (or point `UNSLOTH_BASE_URL` at the machine that runs it), then press **test** in Studio → Context memory (or open `/api/studio/llm-check`).
It reports the exact problem: unreachable server, rejected key, or wrong model. A small local model can wrap or break JSON, so replies are repaired and retried once; if the model still fails, the tested blueprints are used and Studio says so.
The AI only *tunes* blueprints (adds fields/modules, names) or designs one for unknown domains; the runtime code is always the tested template.
The key stays in `.env` (git-ignored), is never logged and never returned by any endpoint.

## Design & look (a different UI for every project)
Studio no longer gives every project the same screen. **Design & look** (left side, under Options) controls it:
* **Style**: *Auto* picks one of six looks from the project name (a different one for different projects, the same one when you rebuild the same project), or choose **Classic, Midnight, Aurora, Paper, Vivid, Neon**.
* **Reference image**: drop, choose or paste (Ctrl+V) a screenshot or mock-up. Studio measures its **background, card colour, accent colour, colour palette, dark/light and where the menu is (left, top or floating)** and builds the app in that look. PNG, JPG, WebP, GIF, BMP and SVG work (anything your browser can open; HEIC only in Safari). The picture is analysed in your browser and never uploaded; only a few colour values are sent.
* **Menu / Mode / Cards / Corners**: override any single part (for example keep the picture's colours but force a top menu).
* The preview and the downloaded project use the same look. The accent colour of a reference image becomes the brand colour unless you pick a colour yourself.
* Honest limit: this copies colours, mode and menu position. It does not copy exact fonts, spacing, icons, illustrations or a page layout that is very different from a dashboard.

## Team workspace
* Everyone creates an account on the login screen (name, email, password). Passwords are PBKDF2-hashed; sessions last 7 days.
* Every API call needs a login (except health/signup/login). Set `TEAM_AUTH=off` to turn this off for solo use.
* The **Team** chip (bottom-right) opens: **Members** (who joined, how many projects/actions), **Activity** (who generated, refined, edited, ran, verified, downloaded or deleted what, with their prompt) and **Projects** (every project with its creator; Run and ZIP buttons). Filter any tab by member.
* Everyone sees everyone's projects and activity; projects made before accounts existed show "Before accounts existed".
* Data is stored in `backend/outputs/context_memory.db` (tables `team_users`, `team_activity`, `team_owner`).

## Run and verify
**Start the backend with `start-backend.bat` (or `uvicorn app:app --port 8000`) - without `--reload`.** Generating writes many `.py` files and `--reload` restarts the server when it sees them, which stops a running app.
* **Studio → Run tab**, **History → ▶ button** and **Team → Projects → Run** start the generated project on this machine (127.0.0.1, ports 9100-9199) in a private copy under your home folder (`~/.agent_factory/runs/`, change with `AGENT_FACTORY_RUNS`).
* The first run installs packages (Python venv or `npm install`); later runs start in seconds. Needs Node 18+ for Express projects.
* The page shows live status, logs, the running app in Desktop / Tablet / Phone frames and the login (`admin@example.com` / `admin123`).
* **Verify it works** checks health, login, every module's list, the dashboard and a create → read → delete round trip.
* Initiatives (starter template) projects are executed as a script and their output is shown.
* Runs stop when the factory stops. Each run starts from a fresh seeded database.

## Landing Page & Conversion Optimization Engine (brief build 03)
Prompt: `Agentic Landing Page & Conversion Optimization Engine`. Generates 12 modules following the brief's pipeline:
Sites · Pages (crawl results) · Funnels + steps (drop-off) · Diagnoses · Page variants · Experiments + arms (visitors, conversions, revenue, uplift, confidence) · Leads (quality score) · Conversion events (attribution model) · Agent runs (the six agents) · Publishing controls.
**Not generated yet** (next build step): the website crawler, live traffic splitter, tracking snippet, GA4/GTM/CRM connectors, automatic statistical test, and agents that actually run. The tool is where their results are stored, reviewed and approved.

## Technology choice — what is real
`Stack` shows two columns: **Recommended** (what we would pick for that product) and **Generated** (what is in the ZIP). Today the ZIP is always a responsive web app + API.
Mobile/desktop requests get a **PWA** (installable on phones and from Chrome/Edge on desktop). Native React Native/Flutter/Electron/Tauri shells are *not* generated.

## Honest limits
* PostgreSQL path is included (docker-compose) but was not run in the build environment (SQLite was).
* Generated apps are CRUD/workflow business tools driven by a data model; heavy custom logic (payments gateways, e-invoicing, integrations) still needs developers.
* Default admin is `admin@example.com / admin123`: change `ADMIN_PASSWORD` and `SECRET_KEY` before deploying.

## Tests
`cd backend && pytest -q` (Studio + original; uses a temporary database). Generated projects: `pytest -q` (Python) or `npm test` (Node).
