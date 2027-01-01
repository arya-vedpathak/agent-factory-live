"""Requirement analysis: read the brief the way a solution architect would.

Finds capabilities (payments, subscriptions, tax, offline, realtime, notifications, uploads, maps, AI, scraping…), named
integrations (Razorpay, Supabase, WhatsApp…), audience, scale and compliance needs. The result drives the stack decision,
is shown in Studio, and is written into the project README, so every choice can be traced back to the prompt."""
from __future__ import annotations

import re

# key: (label, regex, what it means for the build)
CAPABILITIES = {
    "payments": ("Online payments", r"\b(payment gateway|online payment|pay online|upi|razorpay|stripe|paytm|phonepe|checkout|card payment|collect payment)s?\b", "Payment gateway with server-side order creation and signed webhook verification."),
    "subscriptions": ("Subscriptions / recurring billing", r"(\bsubscription|\brecurring|\bper month|/\s?month|\bmonthly plan|\bsaas plan|\bbilling cycle|\brenewal)", "Plans, renewals and dunning via the gateway's subscription API."),
    "tax": ("GST / tax invoices", r"\b(gst|vat|tax invoice|hsn|e-?invoice|tds)\b", "Tax fields on items and invoices, tax-wise totals and printable invoices."),
    "inventory": ("Inventory & stock", r"\b(inventory|stock|sku|warehouse|reorder|barcode|grocery|kirana|retail)\b", "Stock levels, movements and low-stock alerts."),
    "booking": ("Bookings & scheduling", r"\b(booking|appointment|reservation|schedule|calendar|slot)s?\b", "Calendar slots with conflict checks."),
    "realtime": ("Real-time updates", r"\b(real[- ]?time|live update|live tracking|chat|websocket|instant)\b", "Push updates to every open screen."),
    "notifications": ("Notifications", r"\b(notification|alert|reminder|sms|whatsapp|email|push notification)s?\b", "Email / SMS / WhatsApp messages on key events."),
    "offline": ("Works offline", r"\b(offline|no internet|poor network|low connectivity)\b", "Local cache and sync when the connection returns."),
    "mobile": ("Phone app", r"\b(android|ios|mobile app|play store|app store|apk|smartphone)\b", "Installable on phones; store listing needs a native or TWA wrapper."),
    "multitenant": ("Multiple businesses / tenants", r"\b(multi[- ]?tenant|multiple (shops|stores|branches|companies|businesses)|each (shop|store|client) has|saas)\b", "Every record scoped to an organisation; per-tenant admin."),
    "roles": ("Roles & permissions", r"\b(role|permission|admin panel|staff access|manager|cashier|owner login)s?\b", "Role-based access for owners, managers and staff."),
    "reports": ("Reports & analytics", r"\b(report|analytics|dashboard|insight|kpi|chart|forecast)s?\b", "Dashboards, trends and exportable reports."),
    "ai": ("AI features", r"\b(ai|machine learning|ml|predict|recommendation|chatbot|llm|gpt|nlp)\b", "Model calls from the backend; Python ecosystem preferred."),
    "scraping": ("Web data / scraping", r"\b(scrap(e|ing|er)|crawl(er|ing)?|competitor price|extract (data|prices) from)\b", "Built-in web scraper with robots.txt respect and private-network protection."),
    "uploads": ("Files & images", r"\b(upload|attachment|document|photo|image|pdf|receipt scan|kyc)s?\b", "Object storage for files with size and type checks."),
    "maps": ("Maps & location", r"\b(map|location|gps|geo|delivery route|nearby|address lookup)s?\b", "Map view and location fields."),
    "ecommerce": ("Online store", r"\b(e-?commerce|online store|storefront|shopping cart|catalogue|catalog|order online)\b", "Customer-facing catalogue, cart and order flow."),
    "multilingual": ("Multiple languages", r"\b(hindi|marathi|tamil|telugu|bengali|multilingual|multi-language|translation|regional language)s?\b", "Translatable UI strings."),
    "search": ("Search", r"\b(search|filter|find)\b", "Full-text search over key fields."),
    "export": ("Import / export", r"\b(excel|csv|export|import|tally|google sheet)s?\b", "CSV import and export on every module."),
}
INTEGRATIONS = {
    "Razorpay": r"\brazorpay\b", "Stripe": r"\bstripe\b", "UPI": r"\bupi\b", "Supabase": r"\bsupabase\b", "Firebase": r"\bfirebase\b", "WhatsApp": r"\bwhatsapp\b",
    "Google Sheets": r"\bgoogle sheets?\b", "Tally": r"\btally\b", "Shopify": r"\bshopify\b", "GA4": r"\b(ga4|google analytics)\b", "Google Maps": r"\bgoogle maps?\b",
    "Play Store": r"\bplay (store|console)\b", "Twilio": r"\btwilio\b", "MSG91": r"\bmsg91\b", "Zoho": r"\bzoho\b", "HubSpot": r"\bhubspot\b", "Salesforce": r"\bsalesforce\b",
}


def summarize(prompt: str, fallback: str = "") -> str:
    """One clean sentence describing the product, written from the user's own words."""
    t = re.sub(r"\s+", " ", (prompt or "")).strip()
    if len(t.split()) < 4:
        return fallback
    t = re.split(r"(?<=[.!?])\s", t)[0].rstrip(".!? ")
    t = re.sub(r"^(please\s+)?(i want( you)?( to)?|i need|we need|can you|build|create|make|develop|generate|design)\s+(me\s+)?(a|an|the)?\s*", "", t, flags=re.I)
    t = re.sub(r"\b(using|in) (python|react|node|fastapi|django|flask)\b.*$", "", t, flags=re.I).strip(" ,")
    if not t:
        return fallback
    t = t[0].upper() + t[1:]
    if len(t) > 100:  # keep the product statement, drop the feature list
        for sep in (":", " - ", " with ", " including ", " that ", ", "):
            i = t.find(sep)
            if 25 <= i <= 110:
                t = t[:i]
                break
    t = t.strip(" ,;-")
    return (t[:137] + "…") if len(t) > 140 else t + "."


def analyze(prompt: str) -> dict:
    t = (prompt or "").lower()
    caps = []
    for key, (label, rx, means) in CAPABILITIES.items():
        m = re.search(rx, t)
        if m:
            caps.append({"key": key, "label": label, "evidence": m.group(0).strip(), "means": means})
    integrations = [name for name, rx in INTEGRATIONS.items() if re.search(rx, t)]
    keys = {c["key"] for c in caps}
    audience = "customers (B2C)" if re.search(r"\b(customer app|shoppers|students can|patients can|public|consumer|b2c|order online)\b", t) else \
        "businesses (B2B / SaaS)" if ("subscriptions" in keys or "multitenant" in keys or re.search(r"\bclients?\b|\bshop owners?\b|\bsaas\b", t)) else "internal team"
    big = re.search(r"\b(\d{2,3},?000|lakh|million|thousands of|high traffic|scal(e|able)|enterprise|nationwide)\b", t)
    scale = "large (plan for caching, queues and horizontal scaling)" if big else ("medium (multiple teams or outlets)" if re.search(r"\b(branches|outlets|chain|franchise|multi)\b", t) else "small to medium")
    compliance = []
    if "tax" in keys:
        compliance.append("GST-compliant invoices (GSTIN, HSN/SAC, tax-wise totals)")
    if "mobile" in keys or "Play Store" in integrations:
        compliance.append("Google Play policies: privacy policy URL, data-safety form, account deletion inside the app")
    if "payments" in keys:
        compliance.append("Never store card data; verify gateway webhook signatures (PCI-DSS scope stays with the gateway)")
    if re.search(r"\b(personal data|aadhaar|pan|kyc|patient|medical|health)\b", t):
        compliance.append("Indian DPDP Act: consent, purpose limitation and data-deletion requests")
    price = re.search(r"(?:rs\.?|₹|inr)\s?(\d[\d,]*)\s*(?:/|per)\s*(month|year|mo)", t)
    return {"summary": summarize(prompt), "capabilities": caps, "integrations": integrations, "audience": audience, "scale": scale, "compliance": compliance,
            "pricing": f"₹{price.group(1)} per {'year' if price.group(2) == 'year' else 'month'}" if price else None}
