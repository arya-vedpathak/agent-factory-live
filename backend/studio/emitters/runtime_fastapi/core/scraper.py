"""Web scraper module: fetch a public page (or crawl a few pages of one site) and extract structured data.

Extracts title, meta/SEO tags, headings, links, images, tables, emails, phone numbers, JSON-LD (products, prices, organisations)
and any custom CSS selectors you give it. Results are stored in the `app_scrape_jobs` table so the team can review, export or
import them into a module.

Safety built in:
  * only http/https; private, loopback and link-local addresses are refused (SCRAPER_ALLOW_PRIVATE=true to allow, e.g. intranet)
  * every redirect hop is re-checked, at most 5 hops; 15 s timeout; 3 MB per page
  * robots.txt is respected by default (SCRAPER_RESPECT_ROBOTS=false to turn off for sites you own)
  * one polite request at a time per crawl, at most 25 pages
Only scrape sites whose terms allow it."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import time
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import Column, DateTime, Integer, String, Table, Text, delete, func, insert, select

from .crud import HttpError
from .database import engine, metadata

UA = "Mozilla/5.0 (compatible; AppScraper/1.0; +https://example.com/bot)"
MAX_BYTES = 3 * 1024 * 1024
TIMEOUT = 15.0
MAX_PAGES = 25

jobs = Table(
    "app_scrape_jobs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("url", String(1000), nullable=False),
    Column("status", String(20), nullable=False),
    Column("title", String(500)),
    Column("pages", Integer, default=1),
    Column("summary", String(500)),
    Column("result", Text),
    Column("created_by", String(200)),
    Column("created_at", DateTime, server_default=func.now()),
)


def _flag(name: str, default: bool) -> bool:
    v = os.getenv(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes")


# ---------------- safe fetching ----------------
def check_url(url: str) -> str:
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise HttpError(400, "Enter a valid http(s) web address.")
    if not _flag("SCRAPER_ALLOW_PRIVATE", False):
        try:
            infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        except socket.gaierror:
            raise HttpError(400, f"Could not find the website {p.hostname}.")
        for info in infos:
            ip = ipaddress.ip_address(info[4][0].split("%")[0])
            if not ip.is_global:
                raise HttpError(400, "That address points to a private or local network, which the scraper does not access.")
    return url


def fetch(url: str, client: httpx.Client) -> tuple[str, str, int, str]:
    """Return (final_url, body, status, content_type). Follows redirects manually so each hop is checked."""
    for _ in range(6):
        url = check_url(url)
        try:
            with client.stream("GET", url, follow_redirects=False) as r:
                if r.is_redirect and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                ctype = r.headers.get("content-type", "")
                if r.status_code >= 400:
                    return url, "", r.status_code, ctype
                if not re.search(r"html|xml|text|json", ctype, re.I) and ctype:
                    raise HttpError(415, f"The page is not HTML (it is {ctype.split(';')[0]}).")
                chunks, size = [], 0
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        break
                    chunks.append(chunk)
                raw = b"".join(chunks)
                enc = r.encoding or "utf-8"
                try:
                    body = raw.decode(enc, errors="replace")
                except LookupError:
                    body = raw.decode("utf-8", errors="replace")
                return str(r.url), body, r.status_code, ctype
        except httpx.TimeoutException:
            raise HttpError(504, "The website took too long to answer.")
        except httpx.HTTPError as exc:
            raise HttpError(502, f"Could not load the page: {exc.__class__.__name__}.")
    raise HttpError(508, "Too many redirects.")


def robots_allows(url: str, client: httpx.Client, cache: dict) -> bool:
    if not _flag("SCRAPER_RESPECT_ROBOTS", True):
        return True
    p = urlparse(url)
    root = f"{p.scheme}://{p.netloc}"
    if root not in cache:
        rp = robotparser.RobotFileParser()
        try:
            _, body, status, _ = fetch(root + "/robots.txt", client)
            rp.parse(body.splitlines() if status < 400 else [])
        except HttpError:
            rp.parse([])
        cache[root] = rp
    return cache[root].can_fetch(UA, url)


# ---------------- extraction ----------------
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}")


def _clean(s: str | None, n: int = 500) -> str:
    return re.sub(r"\s+", " ", s or "").strip()[:n]


def extract(html: str, url: str, selectors: list[dict] | None = None) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    meta = {}
    for m in soup.find_all("meta"):
        k = m.get("name") or m.get("property")
        if k and m.get("content") and len(meta) < 40:
            meta[k.lower()[:60]] = _clean(m["content"], 400)
    jsonld = []
    for s in soup.find_all("script", type="application/ld+json")[:10]:
        try:
            jsonld.append(json.loads(s.string or ""))
        except (ValueError, TypeError):
            pass
    fields = {}
    for sel in (selectors or [])[:20]:
        name, css = _clean(str(sel.get("name") or sel.get("selector")), 60), str(sel.get("selector") or "").strip()
        if not css:
            continue
        attr = str(sel.get("attr") or "text")
        try:
            found = soup.select(css)[:500]
        except Exception:
            fields[name] = {"error": "Invalid CSS selector"}
            continue

        def val(el):
            if attr == "text":
                return _clean(el.get_text(" "), 2000)
            if attr == "html":
                return str(el)[:5000]
            v = el.get(attr)
            return urljoin(url, v) if attr in ("href", "src") and v else (" ".join(v) if isinstance(v, list) else v)
        fields[name] = [val(e) for e in found] if sel.get("multiple", True) else (val(found[0]) if found else None)
    for t in soup(["script", "style", "noscript", "template", "svg"]):
        t.decompose()
    host = urlparse(url).netloc
    links, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urldefrag(urljoin(url, a["href"]))[0]
        if not href.startswith("http") or href in seen:
            continue
        seen.add(href)
        links.append({"text": _clean(a.get_text(" "), 160), "url": href, "internal": urlparse(href).netloc == host})
        if len(links) >= 300:
            break
    images = [{"src": urljoin(url, i.get("src")), "alt": _clean(i.get("alt"), 200)} for i in soup.find_all("img", src=True)[:120]]
    tables = []
    for t in soup.find_all("table")[:10]:
        rows = [[_clean(c.get_text(" "), 300) for c in tr.find_all(["th", "td"])] for tr in t.find_all("tr")[:300]]
        rows = [r for r in rows if any(r)]
        if not rows:
            continue
        head = t.find("thead")
        headers = rows[0] if (head or t.find("th")) else [f"Column {i + 1}" for i in range(len(rows[0]))]
        body = rows[1:] if headers is rows[0] else rows
        tables.append({"headers": headers, "rows": body})
    text = _clean(soup.get_text(" "), 200000)
    phones = sorted({p.strip() for p in PHONE.findall(text) if 10 <= len(re.sub(r"\D", "", p)) <= 13})[:30]
    return {
        "url": url,
        "title": _clean(soup.title.string if soup.title else meta.get("og:title"), 300),
        "description": meta.get("description") or meta.get("og:description", ""),
        "language": (soup.html.get("lang") if soup.html else "") or "",
        "canonical": next((urljoin(url, l["href"]) for l in soup.find_all("link", href=True) if "canonical" in (l.get("rel") or [])), ""),
        "meta": meta,
        "headings": [{"level": h.name, "text": _clean(h.get_text(" "), 300)} for h in soup.find_all(["h1", "h2", "h3"])[:80] if _clean(h.get_text(" "))],
        "links": links, "images": images, "tables": tables,
        "emails": sorted(set(EMAIL.findall(text)))[:50], "phones": phones,
        "structured_data": jsonld, "fields": fields,
        "word_count": len(text.split()), "text": text[:4000],
    }


# ---------------- jobs ----------------
def run(body: dict, user_email: str | None) -> dict:
    url = str(body.get("url") or "")
    selectors = body.get("selectors") if isinstance(body.get("selectors"), list) else []
    max_pages = max(1, min(int(body.get("max_pages") or 1), MAX_PAGES))
    started = time.time()
    url = check_url(url)
    pages, errors, robots = [], [], {}
    with httpx.Client(headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml"}, timeout=TIMEOUT) as client:
        queue, seen = [url], set()
        while queue and len(pages) < max_pages and time.time() - started < 90:
            u = queue.pop(0)
            if u in seen:
                continue
            seen.add(u)
            if not robots_allows(u, client, robots):
                errors.append({"url": u, "error": "Blocked by the site's robots.txt"})
                continue
            try:
                final, html, status, _ = fetch(u, client)
            except HttpError as exc:
                if not pages and len(seen) == 1:
                    raise
                errors.append({"url": u, "error": exc.detail})
                continue
            if status >= 400:
                if not pages and len(seen) == 1:
                    raise HttpError(502, f"The website answered with HTTP {status}.")
                errors.append({"url": u, "error": f"HTTP {status}"})
                continue
            data = extract(html, final, selectors)
            data["status"] = status
            pages.append(data)
            if max_pages > 1:
                for link in data["links"]:
                    if link["internal"] and link["url"] not in seen and link["url"] not in queue:
                        queue.append(link["url"])
                time.sleep(0.3)
    if not pages:
        raise HttpError(422, errors[0]["error"] if errors else "Nothing could be scraped.")
    first = pages[0]
    result = {**first, "pages": [{"url": p["url"], "title": p["title"], "status": p["status"], "word_count": p["word_count"],
                                  "h1": next((h["text"] for h in p["headings"] if h["level"] == "h1"), ""), "description": p["description"]} for p in pages],
              "errors": errors, "elapsed_ms": int((time.time() - started) * 1000)}
    summary = f"{len(first['links'])} links · {len(first['tables'])} tables · {len(first['emails'])} emails" + (f" · {len(pages)} pages" if len(pages) > 1 else "")
    with engine.begin() as c:
        jid = c.execute(insert(jobs).values(url=url, status="done", title=first["title"][:500], pages=len(pages), summary=summary,
                                            result=json.dumps(result, ensure_ascii=False, default=str), created_by=user_email)).inserted_primary_key[0]
    return {"id": jid, "created_by": user_email, **result}


def list_jobs(limit: int = 50) -> dict:
    with engine.connect() as c:
        rows = c.execute(select(jobs.c.id, jobs.c.url, jobs.c.status, jobs.c.title, jobs.c.pages, jobs.c.summary, jobs.c.created_by, jobs.c.created_at)
                         .order_by(jobs.c.id.desc()).limit(max(1, min(limit, 200)))).mappings().all()
    return {"items": [{**dict(r), "created_at": str(r["created_at"] or "")} for r in rows]}


def get_job(jid: int) -> dict:
    with engine.connect() as c:
        r = c.execute(select(jobs).where(jobs.c.id == jid)).mappings().first()
    if not r:
        raise HttpError(404, "Scrape job not found")
    return {"id": r["id"], "created_by": r["created_by"], "created_at": str(r["created_at"] or ""), **json.loads(r["result"] or "{}")}


def delete_job(jid: int) -> dict:
    with engine.begin() as c:
        n = c.execute(delete(jobs).where(jobs.c.id == jid)).rowcount
    if not n:
        raise HttpError(404, "Scrape job not found")
    return {"deleted": True}
