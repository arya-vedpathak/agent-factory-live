"""Deterministic, realistic-looking demo data for any blueprint. Same seed -> same data, so the live preview and the
generated project show identical records. Computed fields are NOT stored here; runtimes recompute them."""
from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, timedelta

FIRST = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Rohan", "Kabir", "Arjun", "Neha", "Priya", "Ananya", "Diya", "Kavya", "Meera", "Sana", "Riya", "Isha",
         "Rahul", "Karan", "Simran", "Pooja", "Amit", "Sneha", "Vikram", "Nisha", "Farhan", "Zoya", "Tanvi", "Manish", "Deepak", "Aisha"]
LAST = ["Sharma", "Verma", "Patel", "Gupta", "Singh", "Khan", "Reddy", "Nair", "Mehta", "Joshi", "Iyer", "Kapoor", "Das", "Bose", "Malhotra", "Chopra", "Rao", "Shah"]
COMPANY = ["Nimbus Labs", "Orbit Retail", "BlueLeaf Foods", "Kestrel Logistics", "Apex Textiles", "Zenith Health", "Lotus Systems", "Pioneer Motors", "Summit Realty",
           "Vertex Pharma", "Horizon Travels", "Mosaic Media", "Cobalt Steel", "Aurora Energy", "Banyan Education", "Crest Finance"]
CITY = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Pune", "Chennai", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow", "Indore", "Surat"]
WORDS = ["Quarterly", "Premium", "Annual", "Express", "Standard", "Deluxe", "Core", "Prime", "Smart", "Rapid", "Classic", "Elite", "Basic", "Pro", "Select", "Urban"]
NOUNS = ["Review", "Package", "Audit", "Upgrade", "Migration", "Onboarding", "Renewal", "Rollout", "Campaign", "Setup", "Workshop", "Contract", "Service", "Plan"]
SENT = ["Follow up required next week.", "Customer asked for a revised quote.", "All documents verified.", "Waiting on approval from the finance team.",
        "Priority account - handle with care.", "Discussed pricing and timelines on call.", "Needs a demo before final decision."]


PEOPLE = {"customers", "contacts", "employees", "students", "patients", "tenants", "members", "teachers", "doctors", "leads", "staff", "users", "guests",
          "visitors", "instructors", "trainers", "drivers", "owners", "agents_people", "candidates", "applicants", "parents", "guardians", "volunteers", "donors"}
ORGS = {"companies", "organizations", "organisations", "clients", "accounts", "suppliers", "vendors", "partners", "brands", "manufacturers", "landlords", "insurers"}
NAME_POOLS = {
    "products": ["Wireless Mouse", "Basmati Rice 5kg", "Cotton Kurta", "LED Desk Lamp", "Steel Water Bottle", "Organic Green Tea", "Bluetooth Speaker", "Notebook A5 Pack",
                 "Running Shoes", "Face Wash 100ml", "Mixer Grinder", "Ceramic Mug Set", "USB-C Charger", "Yoga Mat", "Office Chair", "Masala Chai 250g"],
    "items": "products", "inventory": "products", "stock_items": "products", "menu_items": ["Paneer Tikka", "Masala Dosa", "Veg Biryani", "Cold Coffee", "Butter Naan", "Gulab Jamun"],
    "categories": ["Electronics", "Groceries", "Home & Kitchen", "Personal Care", "Stationery", "Beverages", "Apparel", "Sports & Fitness", "Furniture", "Snacks"],
    "warehouses": ["Mumbai Central Warehouse", "Pune Fulfilment Hub", "Delhi North Depot", "Bengaluru South Store", "Hyderabad Dock"],
    "branches": ["Andheri Branch", "Koramangala Branch", "Connaught Place Branch", "Banjara Hills Branch", "Salt Lake Branch"], "stores": "branches", "locations": "branches", "outlets": "branches",
    "courses": ["Data Science Fundamentals", "Full-Stack Web Development", "Digital Marketing Essentials", "Financial Accounting", "UI/UX Design Basics", "Spoken English", "Python for Beginners", "Cloud Computing 101"],
    "lessons": ["Introduction", "Core Concepts", "Hands-on Lab", "Case Study", "Revision & Quiz", "Project Walkthrough", "Advanced Topics", "Wrap-up"],
    "projects": ["Website Redesign", "Mobile App Launch", "ERP Migration", "Q3 Marketing Push", "Warehouse Automation", "Customer Portal", "Data Lake Setup", "Brand Refresh"],
    "plans": ["Starter", "Growth", "Business", "Enterprise", "Pro Annual", "Team Monthly"],
    "departments": ["Operations", "Finance", "Human Resources", "Sales", "Engineering", "Customer Support", "Marketing"], "teams": "departments",
    "rooms": ["Room 101", "Room 102", "Deluxe 201", "Deluxe 202", "Suite 301", "Suite 302", "Room 103", "Executive 401"],
    "properties": ["Sea View Residency", "Green Park Towers", "Lake Side Villas", "Metro Heights", "Palm Grove Apartments", "Sunrise Enclave", "Royal Court", "Silver Oak Homes"],
    "units": ["Unit A-101", "Unit A-102", "Unit B-201", "Unit B-202", "Unit C-301", "Unit C-302"],
    "sites": ["Acme Store", "BlueLeaf Foods", "Nimbus SaaS", "Orbit Fashion", "Zenith Clinics", "Lotus Learning"],
    "funnels": ["Free Trial Signup", "Checkout Flow", "Demo Request", "Newsletter Opt-in", "Lead Magnet Download", "Pricing to Purchase"],
    "campaigns": ["Diwali Mega Sale", "Summer Launch", "Back to School", "New Year Offer", "Monsoon Discounts", "Referral Drive"],
    "services": ["General Consultation", "Annual Maintenance", "Installation", "Premium Support", "Deep Cleaning", "Health Check-up"],
    "subjects": ["Mathematics", "Science", "English", "History", "Computer Science", "Economics", "Physics", "Chemistry"],
    "classes": ["Grade 6 - A", "Grade 7 - B", "Grade 8 - A", "Grade 9 - C", "Grade 10 - A", "Grade 11 - Science"],
    "vehicles": ["MH-12 AB 1234", "MH-14 CD 5678", "KA-01 EF 9012", "DL-03 GH 3456", "TS-09 JK 7890"],
    "events": ["Product Launch", "Annual Meetup", "Investor Day", "Tech Workshop", "Customer Summit", "Hackathon"],
    "agents": ["Crawler Agent", "Diagnosis Agent", "Copywriter Agent", "Experiment Agent", "Lead Scoring Agent", "Publishing Agent"],
    "pipelines": ["Enterprise Sales", "SMB Sales", "Partnerships", "Renewals"], "stages": ["Prospecting", "Qualified", "Proposal", "Negotiation", "Won"],
    "assets": ["Dell Latitude 5440", "MacBook Air M3", "HP LaserJet Pro", "Epson Projector", "Cisco Router", "iPhone 15"],
    "room_types": ["Standard", "Deluxe", "Suite", "Executive", "Family", "Presidential"],
    "pages": ["Home", "Pricing", "Product Tour", "Checkout", "Contact Us", "Blog", "Features", "Sign Up"],
    "funnel_steps": ["Landing page", "Sign-up form", "Pricing page", "Checkout", "Thank-you page"],
    "activities": ["Discovery call", "Send proposal", "Product demo", "Follow-up email", "Contract review", "Onboarding call", "Quarterly review"],
    "tasks": ["Prepare quote", "Update stock sheet", "Call supplier", "Review invoice", "Design mock-ups", "Fix login bug", "Plan sprint", "Write release notes"],
    "tickets": ["Cannot log in", "Payment failed", "Refund request", "App crashes on start", "Wrong invoice amount", "Feature request: export", "Slow dashboard"],
    "deals": ["Annual license - Nimbus", "Store rollout - Orbit", "Cloud migration - Lotus", "Support renewal - Apex", "Pilot project - Zenith", "Expansion - Kestrel"],
    "tags": ["Priority", "VIP", "Follow-up", "New", "Wholesale", "Repeat"],
}
ORG_EXTRA = {"suppliers": ["Shree Ganesh Traders", "Metro Wholesale Co.", "Prime Packaging Pvt Ltd", "Sunrise Distributors", "National Agro Supplies", "Bharat Electronics Supply"],
             "vendors": "suppliers", "manufacturers": "suppliers"}


def _pool(key):
    v = NAME_POOLS.get(key)
    while isinstance(v, str):
        v = NAME_POOLS.get(v)
    return v


def entity_name(ent_key: str, i: int, r) -> str:
    """A believable `name` for a record of this module."""
    k = ent_key.lower()
    if k in PEOPLE or k.endswith(("_members", "_people", "_staff")):
        return _person(r)
    if k in ORGS:
        extra = ORG_EXTRA.get(k)
        while isinstance(extra, str):
            extra = ORG_EXTRA.get(extra)
        pool = extra or COMPANY
        return pool[i % len(pool)] if i < len(pool) else f"{r.choice(pool)} {i // len(pool) + 1}"
    pool = _pool(k) or _pool(k.rstrip("s")) or _pool(k + "s")
    if pool:
        return pool[i % len(pool)] if i < len(pool) else f"{pool[i % len(pool)]} {i // len(pool) + 1}"
    return f"{r.choice(WORDS)} {r.choice(NOUNS)}"


def _rng(*parts) -> random.Random:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def _order(bp):
    by = {e["key"]: e for e in bp["entities"]}
    done, out = set(), []
    def visit(k, stack=()):
        if k in done or k in stack:
            return
        for f in by[k]["fields"]:
            if f["type"] == "ref" and f["ref"] in by and f["ref"] != k:
                visit(f["ref"], stack + (k,))
        done.add(k)
        out.append(k)
    for e in bp["entities"]:
        visit(e["key"])
    return out


def _person(r):
    return f"{r.choice(FIRST)} {r.choice(LAST)}"


def _value(f, ent, i, r, today, ids):
    n, t = f["name"], f["type"]
    if t == "enum":
        opts = f["options"]
        w = [max(1, len(opts) - j) for j in range(len(opts))]
        if f.get("default") in opts:
            w[opts.index(f["default"])] += 2
        return r.choices(opts, weights=w)[0]
    if t == "bool":
        return r.random() < 0.65
    if t == "ref":
        pool = ids.get(f["ref"]) or []
        return r.choice(pool) if pool else None
    if t == "email":
        return f"{_person(r).lower().replace(' ', '.')}{r.randint(1, 99)}@example.com"
    if t == "phone":
        return f"+91 {r.randint(70000, 99999)} {r.randint(10000, 99999)}"
    if t == "url":
        return f"https://example.com/{n}/{r.randint(100, 999)}"
    if t in ("date", "datetime"):
        later = any(k in n for k in ("due", "end", "expected", "valid", "renew", "to_date", "check_out", "scheduled", "expires"))
        off = r.randint(2, 75) if later else -r.randint(0, 150)
        d = today + timedelta(days=off)
        if t == "date":
            return d.isoformat()
        return datetime(d.year, d.month, d.day, r.randint(9, 18), r.choice([0, 15, 30, 45])).isoformat(timespec="minutes")
    if t == "percent" and "confidence_target" in n:
        return 95
    if t == "percent" and n in ("confidence",):
        return r.choice([62, 71, 80, 88, 93, 96, 98])
    if t == "percent" and "uplift" in n:
        return r.choice([3, 5, 8, 12, 15, 20])
    if t == "percent" and n.endswith("conv_rate"):
        return round(r.uniform(1.4, 6.5), 1)
    if t == "percent" and "tax" in n:
        return r.choice([5, 12, 18])
    if t == "percent" and any(k in n for k in ("commission", "discount")):
        return r.choice([2, 5, 10, 15])
    if t == "percent":
        return r.choice([0, 5, 10, 12, 18, 25, 50, 75, 100]) if "progress" not in n else r.choice([0, 20, 45, 60, 80, 100])
    if t == "money" and n == "amount" and ent["key"] in ("payments", "rent_payments"):
        return float(r.choice([500, 1000, 1500, 2500, 5000]))
    if t == "money":
        base = r.choice([499, 999, 1500, 2500, 4800, 7500, 12000, 25000, 48000, 99000])
        if any(k in n for k in ("salary", "budget", "price_yearly", "value", "purchase_price")):
            base *= r.choice([2, 5, 10])
        if any(k in n for k in ("rent", "fee", "rate", "cost")):
            base = max(500, base // 5)
        return float(base)
    if t == "float" and n in ("quantity", "qty", "hours"):
        return float(r.randint(1, 8))
    if t == "float" and n.endswith("_s"):
        return round(r.uniform(1.1, 6.8), 1)
    if t == "float":
        return round(r.uniform(1, 40), 1) if "rating" not in n else round(r.uniform(3.2, 5), 1)
    if t == "int":
        if "rating" in n:
            return r.randint(2, 5)
        if n in ("age",):
            return r.randint(6, 78)
        if n in ("floor", "bedrooms"):
            return r.randint(1, 4)
        if n in ("quantity", "qty", "days", "nights"):
            return r.randint(1, 8)
        if n in ("position",):
            return i % 8 + 1
        if n == "step_order":
            return i % 5 + 1
        if n in ("visitors", "completions"):
            return r.randint(800, 9000)
        if n == "monthly_traffic":
            return r.choice([8000, 15000, 40000, 85000, 160000, 250000])
        if n in ("quality_score", "ux_score", "mobile_score"):
            return r.randint(28, 96)
        if n == "word_count":
            return r.randint(180, 1800)
        if n == "cta_count":
            return r.randint(1, 6)
        if n == "form_fields":
            return r.randint(2, 12)
        if n == "traffic_split":
            return r.choice([10, 20, 50])
        if n == "min_sample":
            return r.choice([500, 1000, 2000, 5000])
        if n == "duration_s":
            return r.randint(4, 95)
        return r.randint(5, 400)
    # text-like
    if n in ("name", "title") and t == "string" and ent["key"].lower() not in PEOPLE and (n == "name" or ent.get("title_field") == "title"):
        return entity_name(ent["key"], i, r)
    if n in ("name", "customer_name", "visitor_name", "author", "manager", "head", "owner", "reviewer", "assigned_to", "assignee", "guardian_name") or n.endswith("_name") and "company" not in n:
        return _person(r)
    if n in ("company", "client") or "company" in n:
        return r.choice(COMPANY)
    if n in ("city", "location", "country") or n.endswith("_city"):
        return r.choice(CITY) if n != "country" else "India"
    if n in ("number", "receipt_no", "roll_no", "sku", "code", "reference", "key_prefix", "slug"):
        pre = {"number": ent["key"][:3].upper(), "sku": "SKU", "code": "OFF", "roll_no": "R", "receipt_no": "RC", "reference": "REF", "key_prefix": "ak", "slug": "org"}[n]
        return f"{pre}-{1000 + i}" if n != "slug" else f"org-{i + 1}"
    if n in ("title", "subject", "description", "label", "task", "test_name", "reason", "diagnosis", "medicines", "feedback", "note", "notes", "message", "body", "comment", "advice") and t in ("string", "text"):
        if t == "text" or n in ("notes", "feedback", "message", "body", "comment", "advice", "description", "medicines"):
            return r.choice(SENT)
        return f"{r.choice(WORDS)} {r.choice(NOUNS)}"
    if n in ("address",):
        return f"{r.randint(1, 240)}, {r.choice(['MG Road', 'Park Street', 'Lake View', 'Civil Lines', 'Sector 21'])}, {r.choice(CITY)}"
    if n in ("month",):
        d = today - timedelta(days=30 * (i % 6))
        return d.strftime("%Y-%m")
    if n in ("period",):
        return f"FY {2023 + i % 3}"
    if n in ("check_in", "check_out"):
        return f"{r.randint(8, 10) if n == 'check_in' else r.randint(17, 19)}:{r.choice(['00', '15', '30', '45'])}"
    if n == "grade":
        return r.choice(["A+", "A", "B+", "B", "C"])
    if n in ("id_proof",):
        return f"ID{r.randint(100000, 999999)}"
    if n in ("job_title", "designation", "occupation", "role", "expertise", "specialization", "subject"):
        return r.choice(["Manager", "Engineer", "Analyst", "Designer", "Accountant", "Consultant", "Coordinator", "Executive"])
    if n in ("name", "department", "team", "category", "unit"):
        return r.choice(["General", "Operations", "Finance", "Support", "Sales", "Engineering"])
    return f"{r.choice(WORDS)} {r.choice(NOUNS)}"


def _funnel_sanity(row: dict, r: random.Random) -> None:
    """Keep experiment / funnel numbers believable: conversions <= visitors, qualified <= conversions, cost < revenue."""
    v = row.get("visitors")
    if not isinstance(v, int):
        return
    if "conversions" in row and "qualified_leads" in row:  # an experiment arm
        row["conversions"] = max(1, int(v * r.uniform(0.02, 0.09)))
        row["qualified_leads"] = int(row["conversions"] * r.uniform(0.3, 0.8))
        row["revenue"] = float(row["conversions"] * r.choice([800, 1500, 2500]))
        row["cost"] = round(row["revenue"] * r.uniform(0.25, 0.6), 2)
        if isinstance(row.get("conv_rate"), (int, float)) or "control_conv_rate" in row:
            base = row["conversions"] / v * 100
            row["control_conv_rate"] = round(base / r.uniform(0.85, 1.25), 1)
    elif isinstance(row.get("completions"), int):  # a funnel step
        row["completions"] = int(v * r.uniform(0.35, 0.8))


def generate_seed(bp: dict, seed: str | int = 7, per_entity: int | None = None, today: date | None = None) -> dict[str, list[dict]]:
    today = today or date.today()
    ids: dict[str, list[int]] = {}
    out: dict[str, list[dict]] = {}
    by = {e["key"]: e for e in bp["entities"]}
    for key in _order(bp):
        e = by[key]
        refs = [f for f in e["fields"] if f["type"] == "ref"]
        is_child = any(f.get("cascade") for f in refs)
        count = per_entity or (14 if is_child else 10)
        if is_child and refs:
            count = max(count, 3 * max(1, len(ids.get(refs[0]["ref"], [])) // 2))
            count = min(count, 40)
        rows, used = [], {}
        for i in range(count):
            r = _rng(seed, bp["key"], key, i)
            row = {"id": i + 1}
            for f in e["fields"]:
                if f.get("computed"):
                    continue
                v = _value(f, e, i, r, today, ids)
                if f["unique"] and isinstance(v, str):
                    seen = used.setdefault(f["name"], set())
                    base, k = v, 1
                    while v in seen:
                        k += 1
                        v = f"{base}-{k}"
                    seen.add(v)
                if f["required"] and v is None:
                    pool = ids.get(f["ref"]) if f["type"] == "ref" else None
                    v = pool[0] if pool else v
                row[f["name"]] = v
            # sanity: end >= start
            for a, b in (("start_date", "end_date"), ("from_date", "to_date"), ("check_in", "check_out"), ("issue_date", "due_date")):
                if a in row and b in row and isinstance(row[a], str) and isinstance(row[b], str) and len(row[a]) == 10 and row[b] < row[a]:
                    row[b] = (date.fromisoformat(row[a]) + timedelta(days=r.randint(5, 60))).isoformat()
            for paid, total in (("paid", "amount"), ("amount_paid", "amount_due")):
                if paid in row and total in row and isinstance(row[paid], (int, float)) and isinstance(row[total], (int, float)):
                    row[paid] = round(row[total] * r.choice([0, 0.5, 1, 1]), 2)
            _funnel_sanity(row, r)
            rows.append(row)
        # line items: spread children over parents so every parent has some
        if is_child:
            cf = next(f for f in refs if f.get("cascade"))
            parents = ids.get(cf["ref"]) or []
            for i, row in enumerate(rows):
                if parents:
                    row[cf["name"]] = parents[i % len(parents)]
        out[key] = rows
        ids[key] = [r_["id"] for r_ in rows]
    return out
