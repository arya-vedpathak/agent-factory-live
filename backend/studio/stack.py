"""Technology decision engine.

Picks the market-standard stack for the requested product and explains why. Two layers:
  * ``recommended`` - what we would pick for production for this kind of product
  * ``generated``   - what this Studio can actually emit and test today (a runnable full-stack project)
They are shown separately so the user is never misled about what is in the ZIP.
"""
from __future__ import annotations

import re

BACKENDS = {
    "fastapi": {"name": "Python · FastAPI + SQLAlchemy", "why": "Typed, async, auto-generated API docs; the default choice for data-heavy business apps and AI/analytics add-ons."},
    "express": {"name": "Node.js · Express + knex", "why": "One language (JavaScript) end to end; very large ecosystem for realtime and integrations."},
}

# What we recommend per product shape. (platform, surfaces, advice)
_RULES = [
    (r"\b(mobile app|android|ios|iphone|flutter|react native|play store|app store)\b", "mobile"),
    (r"\b(desktop app|windows app|mac app|electron|tauri|pos terminal|offline[- ]first)\b", "desktop"),
    (r"\b(game|pygame|unity|3d)\b", "game"),
    (r"\b(landing page|portfolio|blog|marketing site|brochure)\b", "site"),  # skipped for optimisation tools, see detect_platform
]


def detect_platform(text: str) -> str:
    t = (text or "").lower()
    tool_about_pages = re.search(r"\b(conversion|optimi[sz]ation|a/b|ab test|experiment|funnel|engine|analytics)\b", t)
    for pattern, kind in _RULES:
        if kind == "site" and tool_about_pages:
            continue  # a tool that optimises landing pages is a web app, not a brochure site
        if re.search(pattern, t):
            return kind
    return "web"


def _pick_backend(text: str, bp: dict, analysis: dict | None = None) -> tuple[str, str]:
    """Score Python vs Node from what the product needs. Returns (backend_key, reason)."""
    t = (text or "").lower()
    if re.search(r"\b(node|nodejs|node\.js|express|javascript backend|mern|nest\.?js)\b", t):
        return "express", "You asked for Node.js."
    if re.search(r"\b(python|fastapi|django|flask)\b", t):
        return "fastapi", "You asked for Python."
    caps = {c["key"] for c in (analysis or {}).get("capabilities", [])}
    py = [c for c in ("ai", "scraping", "reports") if c in caps]
    node = [c for c in ("realtime",) if c in caps and re.search(r"\b(chat|websocket|live tracking|multiplayer)\b", t)]
    if node and not py:
        return "express", "Real-time chat / live tracking: Node.js handles many open connections with one language end to end."
    if py:
        labels = {"ai": "AI features", "scraping": "web scraping", "reports": "reports & analytics"}
        return "fastapi", f"Python is the strongest ecosystem for {', '.join(labels[c] for c in py)} (pandas, BeautifulSoup, ML libraries)."
    return "fastapi", "Typed, fast and self-documenting (OpenAPI at /docs) - the default for data-driven business apps."


def decide_stack(prompt: str, bp: dict, platform: str | None = None) -> dict:
    from .requirements import analyze
    analysis = analyze(prompt)
    platform = platform or detect_platform(prompt)
    backend, backend_reason = _pick_backend(prompt, bp, analysis)
    caps = {c["key"] for c in analysis["capabilities"]}
    integ = set(analysis["integrations"])
    n_entities = len(bp["entities"])
    heavy = n_entities >= 9
    db_dev = "SQLite (zero setup)"
    db_prod = "PostgreSQL" 
    choices = {
        "backend": {"name": BACKENDS[backend]["name"], "why": f"{backend_reason} {BACKENDS[backend]['why']}"},
        "frontend": {"name": "React 18 + Vite", "why": "Industry-standard component model with a fast build; served as a prebuilt static bundle; editable source is included under frontend-src/."},
        "database": {"name": f"{db_dev} for development → {db_prod} for production", "prod_url_example": "postgresql://user:pass@host:5432/dbname", "why": "SQLite needs no install; PostgreSQL (docker-compose included) is the reliable default for multi-user business data."},
        "auth": {"name": "JWT bearer tokens + PBKDF2 password hashing", "why": "Stateless, works for browser and mobile clients alike."},
        "realtime": {"name": "Server-sent events", "why": "Simple one-way live updates over plain HTTP; no extra infrastructure."},
        "delivery": {"name": "Docker + docker-compose + GitHub Actions CI", "why": "Same container runs locally and in production; tests run on every push."},
    }
    # capability-driven additions (recommended integrations, shown with the reason they were picked)
    if "payments" in caps or "subscriptions" in caps:
        gw = "Razorpay" if ("Razorpay" in integ or "UPI" in integ or (bp.get("brand") or {}).get("currency") == "INR" or "Stripe" not in integ) else "Stripe"
        choices["payments"] = {"name": f"{gw}{' Subscriptions' if 'subscriptions' in caps else ' Checkout'} + signed webhooks", "why": f"{'INR / UPI support and Indian compliance' if gw == 'Razorpay' else 'Global cards and billing'}; orders created server-side, payment confirmed only after webhook signature verification."}
    if "notifications" in caps:
        choices["notifications"] = {"name": "WhatsApp Cloud API · MSG91 SMS · transactional email", "why": "Reach customers on the channel they read; templates for invoices, reminders and alerts."}
    if "uploads" in caps:
        choices["storage"] = {"name": "S3-compatible object storage (Cloudflare R2 / Supabase Storage)", "why": "Files never go in the database; cheap, durable and CDN-friendly."}
    if "offline" in caps:
        choices["offline"] = {"name": "PWA service worker + IndexedDB queue", "why": "Keeps the app usable without network and syncs when back online."}
    if "multitenant" in caps:
        choices["tenancy"] = {"name": "Organisation-scoped rows (PostgreSQL row-level security)", "why": "One deployment safely serves many businesses."}
    if "large" in analysis["scale"]:
        choices["scaling"] = {"name": "PostgreSQL + Redis cache + background worker", "why": "Handles traffic spikes; slow jobs (emails, reports, scraping) run off the request path."}
    if "Supabase" in integ:
        choices["database"] = {"name": "Supabase (managed PostgreSQL) - set DATABASE_URL to the Supabase connection string", "prod_url_example": "postgresql://postgres:PASSWORD@db.PROJECT.supabase.co:5432/postgres",
                               "why": "You asked for Supabase: the generated app speaks PostgreSQL, so it connects directly; auth/storage can move to Supabase later."}
    choices["scraper"] = {"name": "Built-in web scraper module", "why": "Pull public web data (prices, contacts, tables) into any module; respects robots.txt and blocks private networks."}
    notes: list[str] = []
    recommended_platform = {
        "web": "Responsive web app (works on desktop and phone browsers; installable as a PWA later).",
        "mobile": "Mobile request detected: React Native (Expo) or Flutter is the market standard for store-published native apps. This Studio generates the full backend API + a responsive web client that installs on a phone as a PWA ('Add to Home screen'); a native shell is not generated.",
        "desktop": "Desktop request detected: Tauri or Electron wrapping the same web client is the market standard. This Studio generates the backend + web client, which installs as a desktop app from Chrome/Edge (PWA); an Electron/Tauri shell is not generated.",
        "game": "Game request detected: a business-app generator is the wrong tool; use Unity/Godot (or Pygame for a prototype).",
        "site": "Marketing site detected: a static site (Next.js/Astro) is the market standard; the generated admin app is only useful if you also need a back office.",
    }[platform]
    notes.append(recommended_platform)
    if "cro" in (bp.get("meta") or {}).get("domains", []):
        notes.append("Brief stack for this build: Next.js, an experimentation service, event tracking and an analytics warehouse. This Studio generates the tool itself (data model, dashboards, API, login, tests); "
                     "the live traffic splitter, tracking snippet, website crawler, GA4/GTM/CRM connectors and the six agents' automation are not generated and are the next build step.")
    if heavy:
        notes.append(f"{n_entities} modules: consider splitting into services/modules and adding role-based permissions once the team grows.")
    if platform == "mobile":
        notes.append("Fastest route to the Play Store: publish this PWA as a Trusted Web Activity (Bubblewrap / PWABuilder) - same code, signed APK/AAB. Choose React Native when you need device APIs beyond the browser.")
    for c in analysis["compliance"]:
        notes.append(f"Compliance: {c}.")
    rec_front = {"web": "React + Vite (responsive, PWA-ready)", "mobile": "React Native (Expo) or Flutter - or this PWA as a Trusted Web Activity", "desktop": "Tauri or Electron around the React client",
                 "game": "Unity / Godot", "site": "Next.js or Astro"}[platform]
    generated = {"backend_key": backend, "backend": BACKENDS[backend]["name"], "frontend": "React 18 + Vite (prebuilt static bundle, responsive)",
                 "database": "SQLite (dev) / PostgreSQL (prod)", "platform": "Web app (responsive, works on phone and desktop browsers)"}
    return {"platform": platform, "analysis": analysis, "recommended": {"backend": BACKENDS[backend]["name"], "frontend": rec_front, "database": "Supabase (PostgreSQL)" if "Supabase" in integ else db_prod, "platform": recommended_platform},
            "generated": generated, "choices": choices, "notes": notes, "preview_devices": ["desktop", "tablet", "mobile"] + (["desktop-app"] if platform == "desktop" else [])}
