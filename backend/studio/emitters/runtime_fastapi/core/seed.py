"""Load demo data from seed_data.json on first start (only when every table is empty)."""
import json

from sqlalchemy import func, insert, select, text

from .config import ROOT
from .crud import recompute_all
from .database import ORDER, TABLES, engine
from .registry import ENT


def _coerce(f, v):
    from datetime import date, datetime
    if v is None:
        return None
    if f["type"] == "date":
        return date.fromisoformat(str(v)[:10])
    if f["type"] == "datetime":
        return datetime.fromisoformat(str(v)[:16])
    return v


def seed_if_empty() -> bool:
    path = ROOT / "seed_data.json"
    if not path.exists():
        return False
    with engine.connect() as c:
        for k in ENT:
            if c.execute(select(func.count()).select_from(TABLES[k])).scalar():
                return False
    data = json.loads(path.read_text(encoding="utf-8"))
    with engine.begin() as c:
        for key in ORDER:
            e = ENT[key]
            rows = []
            for r in data.get(key, []):
                o = {"id": r["id"]}
                for f in e["fields"]:
                    if not f.get("computed") and f["name"] in r:
                        o[f["name"]] = _coerce(f, r[f["name"]])
                rows.append(o)
            if rows:
                c.execute(insert(TABLES[key]), rows)
        if engine.dialect.name == "postgresql":
            for key in ORDER:
                c.execute(text(f"SELECT setval(pg_get_serial_sequence('{key}', 'id'), COALESCE((SELECT MAX(id) FROM {key}), 1))"))
    recompute_all()
    return True
