"""Builds a data model straight from the modules a prompt names, so an app follows the prompt even without AI.

"Gym management system with members, membership plans, payments and attendance"
    -> Members, Membership plans, Payments (-> member), Attendance (-> member)

Each module gets realistic fields from the words in its name; records such as payments, bookings or attendance
link to the main people-module (members, customers, patients...). Used when no AI engine answers, and to add the
modules a prompt asks for that a ready-made domain blueprint lacks."""
from __future__ import annotations

import re

from .blueprints.dsl import E
from .blueprints.schema import labelize, singularize, slugify

# words that introduce the list of modules
_LEAD = r"(?:with|having|including|includes|to manage|for managing|to track|for tracking|that tracks|that manages|covering|modules?\s*:|features?\s*:|sections?\s*:)"
_STOP = {"a", "an", "the", "and", "or", "of", "for", "to", "with", "all", "their", "its", "my", "our", "full", "complete", "simple",
         "system", "app", "application", "software", "platform", "website", "portal", "tool", "dashboard", "management", "manager",
         "module", "modules", "feature", "features", "page", "pages", "etc", "more", "so", "on", "login", "admin", "panel", "reports",
         "report", "analytics", "currency", "inr", "usd", "eur", "ui", "design", "mobile", "web", "android", "ios", "online", "multiple", "different"}
_NOT_MODULE = re.compile(r"^(?:currency|price in|inr|usd|eur|gbp|aed|dark|light|theme|colour|color|responsive|login|signup|sign up|"
                         r"authentication|dashboard|charts?|reports?|analytics|search|filters?|export|csv|pdf|whatsapp|sms|email notifications?)\b", re.I)

PARTY = ("member", "customer", "client", "patient", "student", "guest", "employee", "staff", "user", "tenant", "vendor", "supplier",
         "driver", "teacher", "trainer", "coach", "lead", "contact", "advertiser", "publisher", "parent", "donor", "volunteer", "owner",
         "resident", "buyer", "seller", "agent", "candidate", "doctor", "player", "artist", "partner", "shop", "company", "companie")


def _is_party(name: str) -> bool:
    w = singularize(slugify(name)).split("_")[-1]
    return any(w.startswith(p) for p in PARTY)


def extract_modules(prompt: str) -> list[str]:
    """The module names listed in a prompt, in order (at most 10)."""
    text = re.sub(r"\s+", " ", prompt or "").strip()
    out: list[str] = []
    found = list(re.finditer(_LEAD + r"\s+(.+?)(?:[.;!?]|$)", text, re.I))
    if not found:  # "... app for properties, agents, site visits and deals" - "for" only when a list follows
        found = [m for m in re.finditer(r"\bfor\s+(.+?)(?:[.;!?]|$)", text, re.I) if re.search(r",|\band\b", m.group(1))]
    for m in found:
        chunk = m.group(1)
        chunk = re.split(r"\b(?:so that|where|which|that|who|for (?:a|an|the|my|our)\b)", chunk, maxsplit=1, flags=re.I)[0]
        for part in re.split(r",|\band\b|&|/|\+", chunk, flags=re.I):
            part = re.sub(r"\([^)]*\)", "", part).strip(" -:'\"")
            if not part or _NOT_MODULE.search(part):
                continue
            words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9-]*", part) if w.lower() not in _STOP]
            if not words or len(words) > 4:
                continue
            name = " ".join(words).lower()
            if len(name) < 3 or any(slugify(name) == slugify(o) for o in out):
                continue
            out.append(name)
    return out[:10]


def _fields_for(name: str, party: str | None) -> tuple[list[str], str, str | None]:
    """(field specs, title field, kanban field) for a module called ``name``."""
    n = name.lower()
    ref = [f"{singularize(party)}_id:ref({party})*"] if party else []

    def has(*words):
        return any(re.search(rf"\b{w}", n) for w in words)

    if _is_party(n):
        return (["name:string*s", "phone:phone s", "email:email s", "joined_on:date", "status:enum(Active|Inactive)=Active", "notes:text"], "name", None)
    if has("plan", "package", "membership", "subscription", "tier"):
        return (["name:string*s", "price:money*", "duration_days:int=30", "description:text", "status:enum(Active|Inactive)=Active"], "name", None)
    if has("payment", "fee", "transaction", "receipt", "collection", "due"):
        return (ref + ["amount:money*", "paid_on:date*", "method:enum(Cash|UPI|Card|Bank transfer)=Cash", "status:enum(Paid|Pending|Failed)=Paid", "notes:text"], "amount", "status")
    if has("expense", "cost", "purchase", "bill"):
        return (["title:string*s", "amount:money*", "spent_on:date*", "category:enum(Rent|Salary|Utilities|Supplies|Other)=Other", "notes:text"], "title", None)
    if has("attendance", "check", "visit", "log"):
        return (ref + ["date:date*", "check_in:string", "check_out:string", "status:enum(Present|Absent|Late)=Present"], "date", "status")
    if has("booking", "appointment", "reservation", "schedule", "session", "slot", "class", "batch"):
        return (ref + ["title:string*s", "date:date*", "time:string", "status:enum(Pending|Confirmed|Completed|Cancelled)=Pending", "amount:money", "notes:text"], "title", "status")
    if has("order", "sale"):
        return (ref + ["order_no:string*su", "order_date:date*", "total:money", "status:enum(New|Processing|Delivered|Cancelled)=New", "notes:text"], "order_no", "status")
    if has("invoice"):
        return (ref + ["number:string*su", "issued_on:date*", "total:money", "status:enum(Draft|Sent|Paid|Overdue)=Draft"], "number", "status")
    if has("proposal", "quote", "quotation", "estimate", "deal", "opportunit", "pipeline"):
        return (ref + ["title:string*s", "value:money", "stage:enum(New|Sent|Negotiation|Won|Lost)=New", "expected_close:date", "notes:text"], "title", "stage")
    if has("task", "ticket", "issue", "follow", "todo", "request", "complaint", "enquir", "inquir"):
        return (ref + ["title:string*s", "due_on:date", "priority:enum(Low|Medium|High)=Medium", "status:enum(Open|In progress|Done)=Open", "notes:text"], "title", "status")
    if has("product", "item", "inventory", "stock", "equipment", "asset", "menu", "medicine", "book"):
        return (["name:string*s", "sku:string s", "price:money", "quantity:int=0", "reorder_level:int=5", "status:enum(Available|Out of stock)=Available"], "name", None)
    if has("room", "course", "service", "program", "event", "workout", "diet", "lesson", "subject", "vehicle", "property", "project"):
        return (["name:string*s", "price:money", "date:date", "description:text", "status:enum(Active|Inactive)=Active"], "name", None)
    if has("review", "feedback", "rating"):
        return (ref + ["rating:int*", "comments:text", "date:date"], "comments", None)
    return (["name:string*s", "date:date", "status:enum(Active|Inactive)=Active", "notes:text"], "name", None)


_ICONS = {"member": "users", "customer": "users", "client": "users", "patient": "users", "student": "users", "payment": "wallet",
          "attendance": "calendar", "booking": "calendar", "appointment": "calendar", "plan": "layers", "order": "shopping-cart",
          "invoice": "file-text", "product": "package", "expense": "wallet", "task": "check-square"}


def entities_for(modules: list[str], existing_party: str | None = None) -> list[dict]:
    """Entity dicts (DSL ``E``) for the given module names; records link to the first people-module."""
    keys = [slugify(m) if slugify(m).endswith("s") or slugify(m).endswith("attendance") else slugify(m) + "s" for m in modules]
    party = existing_party or next((k for m, k in zip(modules, keys) if _is_party(m)), None)
    ents = []
    for m, key in zip(modules, keys):
        fields, title, kanban = _fields_for(m, party if key != party else None)
        icon = next((v for w, v in _ICONS.items() if w in key), "box")
        ents.append(E(key, fields, group="People" if _is_party(m) else "Operations", icon=icon, title=title, kanban=kanban,
                      label=m[:1].upper() + m[1:]))
    return ents


def matches(module: str, entity: dict) -> bool:
    """Does an existing blueprint entity already cover this module name?"""
    a = set(singularize(slugify(module)).split("_")) - {"s"}
    b = set(singularize(entity["key"]).split("_")) | set(singularize(slugify(entity.get("label", ""))).split("_"))
    return bool(a & b)


def app_name(prompt: str) -> str:
    """'Gym management system with members ...' -> 'Gym Management System'."""
    head = re.split(_LEAD, prompt or "", maxsplit=1, flags=re.I)[0]
    m = re.search(r"\s+for\s+(.+)$", head, re.I)
    if m and re.search(r",|\band\b", m.group(1)):  # "Clinic for doctors, patients ..." -> "Clinic"
        head = head[:m.start()]
    head = re.split(r"[.,;!?]", head, maxsplit=1)[0]
    head = re.sub(r"^(?:build|create|make|develop|generate|i want|i need|we need)\s+(?:me\s+)?(?:a|an|the)?\s*", "", head.strip(), flags=re.I)
    small = {"for", "an", "a", "the", "of", "and", "to", "in", "on", "with", "at", "by"}
    words = head.split()[:6]
    out = [w if (w.isupper() and len(w) > 1) else (w.lower() if i and w.lower() in small else w[:1].upper() + w[1:]) for i, w in enumerate(words)]
    return " ".join(out) or "Custom App"


def compose(prompt: str, modules: list[str], bp: dict, name: str | None = None) -> dict:
    """A model with exactly the prompt's modules: ones a ready-made blueprint already defines keep its richer
    fields (plus the records they depend on, like an invoice's customer and its lines); the rest are built here."""
    ents = {e["key"]: e for e in bp["entities"]}
    picked: list[str] = []
    rest: list[str] = []
    for m in modules:
        best = next((k for k, e in ents.items() if matches(m, e) and k not in picked), None)
        (picked.append(best) if best else rest.append(m))
    # keep a ready-made module only if everything it points to is also in the prompt; otherwise build it fresh
    changed = True
    while changed:
        changed = False
        for k in list(picked):
            if any(f.get("type") == "ref" and f.get("ref") in ents and f["ref"] not in picked for f in ents[k]["fields"]):
                picked.remove(k); rest.insert(modules.index(next(m for m in modules if matches(m, ents[k]))), next(m for m in modules if matches(m, ents[k])))
                changed = True
    for k, e in ents.items():  # line items of a kept module (invoice lines ...)
        if k not in picked and re.search(r"(lines|items)$", k) and all(f.get("ref") in picked for f in e["fields"] if f.get("type") == "ref") \
                and any(f.get("type") == "ref" and f.get("cascade") for f in e["fields"]):
            picked.append(k)
    rest = [m for m in modules if m in rest]
    import copy
    chosen = []
    for k in picked:
        e = copy.deepcopy(ents[k])
        e["fields"] = [f for f in e["fields"] if not (f.get("rollup") and f["rollup"].get("entity") not in picked)]
        names = {f["name"] for f in e["fields"]}
        if e.get("list"):
            e["list"] = [c for c in e["list"] if c in names]
        if e.get("kanban") not in names:
            e.pop("kanban", None)
        chosen.append(e)
    party = next((e["key"] for e in chosen if _is_party(e["key"])), None)
    have = {e["key"] for e in chosen}
    chosen += [e for e in entities_for(rest, party) if e["key"] not in have]
    brand = dict(bp.get("brand") or {})
    return {"name": name or app_name(prompt), "tagline": "", "brand": {"color": brand.get("color", "#4f46e5"), "icon": brand.get("icon", "layers"),
            "currency": brand.get("currency")}, "entities": chosen, "dashboard": {"kpis": [], "charts": [], "recent": []}, "meta": {"domains": []}}


def custom_blueprint(prompt: str, modules: list[str], name: str | None = None) -> dict:
    return {"name": name or app_name(prompt), "tagline": "", "brand": {"color": "#4f46e5", "icon": "layers", "currency": None},
            "entities": entities_for(modules), "dashboard": {"kpis": [], "charts": [], "recent": []}, "meta": {"domains": []}}
