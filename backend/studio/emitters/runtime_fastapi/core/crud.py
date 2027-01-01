"""Generic, blueprint-driven CRUD: search / filter / sort / pagination, stored computed values, ref labels."""
from datetime import date, datetime
import re

from sqlalchemy import cast, delete, func, insert, or_, select, String, update
from sqlalchemy.exc import IntegrityError

from . import events
from .computed import evaluate, round_for
from .database import TABLES, engine
from .registry import ENT, ROLLUP_PARENTS

NUM = {"int", "float", "percent", "money"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HttpError(Exception):
    def __init__(self, status, detail, errors=None):
        self.status, self.detail, self.errors = status, detail, errors


def _out_value(f, v):
    if v is None:
        return None
    t = f["type"]
    if t == "bool":
        return bool(v)
    if t == "date":
        return v.isoformat()[:10] if hasattr(v, "isoformat") else str(v)[:10]
    if t == "datetime":
        return (v.isoformat() if hasattr(v, "isoformat") else str(v)).replace(" ", "T")[:16]
    return v


def normalize_out(entity, row):
    out = {"id": row["id"], "created_at": str(row["created_at"]) if row["created_at"] else None, "updated_at": str(row["updated_at"]) if row["updated_at"] else None}
    for f in entity["fields"]:
        out[f["name"]] = _out_value(f, row.get(f["name"]))
    return out


def title_of(entity, row):
    v = row.get(entity["title_field"])
    return str(v) if v not in (None, "") else f"{entity['singular']} #{row['id']}"


def with_labels(conn, entity, rows):
    items = [{**normalize_out(entity, r), "_labels": {}} for r in rows]
    for f in entity["fields"]:
        if f["type"] != "ref":
            continue
        ids = list({i[f["name"]] for i in items if i[f["name"]] is not None})
        if not ids:
            continue
        t = TABLES[f["ref"]]
        tmap = {r["id"]: title_of(ENT[f["ref"]], dict(r)) for r in conn.execute(select(t).where(t.c.id.in_(ids))).mappings()}
        for it in items:
            if it[f["name"]] is not None:
                it["_labels"][f["name"]] = tmap.get(it[f["name"]], f"#{it[f['name']]}")
    return items


def _parse_date(v, with_time):
    s = str(v).replace(" ", "T")
    try:
        return datetime.fromisoformat(s[:16] if with_time else s[:10]) if with_time else date.fromisoformat(s[:10])
    except ValueError:
        return None


def prepare(entity, body, partial):
    data, errors = {}, {}
    for f in entity["fields"]:
        if f.get("computed"):
            continue
        name = f["name"]
        if partial and name not in body:
            continue
        v = body.get(name)
        if v == "" or v is None:
            v = None
        if v is None and not partial and f.get("default") is not None:
            d = f["default"]
            v = (datetime.now().isoformat()[:16] if f["type"] == "datetime" else date.today().isoformat()) if d == "today" else d
        if v is None:
            if f.get("required") and f["type"] != "bool":
                errors[name] = "This field is required"
            data[name] = False if f["type"] == "bool" else None
            continue
        t = f["type"]
        if t in NUM or t == "ref":
            try:
                v = float(v)
            except (TypeError, ValueError):
                errors[name] = f"{f['label']} must be a number"
                continue
            if v != v or v in (float("inf"), float("-inf")):
                errors[name] = f"{f['label']} must be a number"
                continue
            v = int(v) if t in ("int", "ref") else (round(v, 2) if t == "money" else v)
        elif t == "bool":
            v = v is True or str(v).lower() in ("true", "1", "yes")
        elif t in ("date", "datetime"):
            p = _parse_date(v, t == "datetime")
            if p is None:
                errors[name] = f"{f['label']} is not a valid {'date and time' if t == 'datetime' else 'date'}"
                continue
            v = p
        else:
            v = str(v)
            if t == "enum" and v not in f["options"]:
                errors[name] = f"{f['label']} must be one of: {', '.join(f['options'])}"
                continue
            if t == "email" and not EMAIL.match(v):
                errors[name] = "Enter a valid email address"
                continue
            if t != "text" and len(v) > 500:
                errors[name] = "Too long"
                continue
        data[name] = v
    return data, errors


def check_refs_unique(conn, entity, data, self_id, errors):
    tbl = TABLES[entity["key"]]
    for f in entity["fields"]:
        v = data.get(f["name"])
        if v is None or f.get("computed"):
            continue
        if f["type"] == "ref":
            rt = TABLES[f["ref"]]
            if not conn.execute(select(rt.c.id).where(rt.c.id == v)).first():
                errors[f["name"]] = f"{f['label']} does not exist"
        elif f.get("unique"):
            q = select(tbl.c.id).where(tbl.c[f["name"]] == v)
            if self_id is not None:
                q = q.where(tbl.c.id != self_id)
            if conn.execute(q).first():
                errors[f["name"]] = f"{f['label']} must be unique"


def recompute(conn, key, rid, propagate=True, extra_parents=()):
    entity, tbl = ENT[key], TABLES[key]
    row = conn.execute(select(tbl).where(tbl.c.id == rid)).mappings().first()
    if not row:
        return
    row = dict(row)
    patch = {}
    for name in entity.get("computed_order", []):
        f = entity["fmap"][name]
        if f.get("rollup"):
            r = f["rollup"]
            ct = TABLES[r["entity"]]
            col = ct.c.id if r["agg"] == "count" else ct.c[r["field"]]
            fn = {"count": func.count, "sum": func.sum, "avg": func.avg, "min": func.min, "max": func.max}[r["agg"]]
            val = conn.execute(select(fn(col)).where(ct.c[r["fk"]] == rid)).scalar()
            patch[name] = round_for(f["type"], float(val or 0))
        elif f.get("formula"):
            patch[name] = round_for(f["type"], evaluate(f["formula"], {**row, **patch}))
        row[name] = patch[name]
    if patch:
        conn.execute(update(tbl).where(tbl.c.id == rid).values(**patch))
    if propagate:
        propagate_up(conn, key, row, extra_parents)


def propagate_up(conn, key, row, extra_parents=()):
    for parent, field in ROLLUP_PARENTS.get(key, []):
        fk = ENT[parent]["fmap"][field]["rollup"]["fk"]
        ids = {row.get(fk) if row else None}
        for pk, pid in extra_parents:
            if pk == f"{parent}.{fk}":
                ids.add(pid)
        for pid in ids:
            if pid is not None:
                recompute(conn, parent, pid, True)


def recompute_all():
    with engine.begin() as conn:
        for _ in range(3):
            for key in ENT:
                t = TABLES[key]
                for (rid,) in conn.execute(select(t.c.id)).all():
                    recompute(conn, key, rid, False)


def announce(key):
    events.publish(key)
    for parent, _ in ROLLUP_PARENTS.get(key, []):
        events.publish(parent)


def list_rows(key, q: dict):
    entity, tbl = ENT[key], TABLES[key]
    conds = []
    text = str(q.get("q", "")).strip().lower()
    cols = [f["name"] for f in entity["fields"] if f.get("searchable")]
    if text and cols:
        conds.append(or_(*[func.lower(cast(tbl.c[c], String)).like(f"%{text}%") for c in cols]))
    for name, raw in q.items():
        f = entity["fmap"].get(name)
        if name in ("q", "sort", "page", "page_size", "token") or not f or raw in ("", None):
            continue
        try:
            if f["type"] == "bool":
                v = str(raw).lower() in ("1", "true", "yes")
            elif f["type"] in ("ref", "int"):
                v = int(raw)
            elif f["type"] in NUM:
                v = float(raw)
            else:
                v = raw
        except ValueError:
            continue
        conds.append(tbl.c[name] == v)
    sort = str(q.get("sort") or entity.get("sort") or "-id")
    col = sort.lstrip("-")
    sc = tbl.c[col] if col in tbl.c else tbl.c.id
    try:
        page = max(1, int(q.get("page", 1)))
        size = max(1, min(int(q.get("page_size", 25)), 1000))
    except ValueError:
        page, size = 1, 25
    with engine.connect() as conn:
        total = conn.execute(select(func.count()).select_from(tbl).where(*conds)).scalar()
        rows = conn.execute(select(tbl).where(*conds).order_by(sc.desc() if sort.startswith("-") else sc.asc(), tbl.c.id.desc()).limit(size).offset((page - 1) * size)).mappings().all()
        items = with_labels(conn, entity, [dict(r) for r in rows])
    return {"items": items, "total": total, "page": page, "page_size": size}


def options(key):
    entity, tbl = ENT[key], TABLES[key]
    with engine.connect() as conn:
        rows = conn.execute(select(tbl).order_by(tbl.c[entity["title_field"]]).limit(500)).mappings().all()
    return [{"id": r["id"], "label": title_of(entity, dict(r))} for r in rows]


def get_row(key, rid):
    entity, tbl = ENT[key], TABLES[key]
    with engine.connect() as conn:
        row = conn.execute(select(tbl).where(tbl.c.id == rid)).mappings().first()
        if not row:
            raise HttpError(404, f"{entity['singular']} not found")
        return with_labels(conn, entity, [dict(row)])[0]


def create_row(key, body):
    entity, tbl = ENT[key], TABLES[key]
    data, errors = prepare(entity, body or {}, False)
    with engine.begin() as conn:
        check_refs_unique(conn, entity, data, None, errors)
        if errors:
            raise HttpError(422, "Please fix the highlighted fields", errors)
        rid = conn.execute(insert(tbl).values(**data)).inserted_primary_key[0]
        recompute(conn, key, rid)
    announce(key)
    return get_row(key, rid)


def update_row(key, rid, body):
    entity, tbl = ENT[key], TABLES[key]
    data, errors = prepare(entity, body or {}, True)
    with engine.begin() as conn:
        existing = conn.execute(select(tbl).where(tbl.c.id == rid)).mappings().first()
        if not existing:
            raise HttpError(404, f"{entity['singular']} not found")
        check_refs_unique(conn, entity, data, rid, errors)
        if errors:
            raise HttpError(422, "Please fix the highlighted fields", errors)
        old = []
        for parent, field in ROLLUP_PARENTS.get(key, []):
            fk = ENT[parent]["fmap"][field]["rollup"]["fk"]
            if fk in data:
                old.append((f"{parent}.{fk}", existing[fk]))
        conn.execute(update(tbl).where(tbl.c.id == rid).values(**data, updated_at=func.now()))
        recompute(conn, key, rid, True, old)
    announce(key)
    return get_row(key, rid)


def delete_row(key, rid):
    entity, tbl = ENT[key], TABLES[key]
    try:
        with engine.begin() as conn:
            row = conn.execute(select(tbl).where(tbl.c.id == rid)).mappings().first()
            if not row:
                raise HttpError(404, f"{entity['singular']} not found")
            row = dict(row)
            conn.execute(delete(tbl).where(tbl.c.id == rid))
            for parent, field in ROLLUP_PARENTS.get(key, []):
                fk = ENT[parent]["fmap"][field]["rollup"]["fk"]
                if row.get(fk) is not None:
                    recompute(conn, parent, row[fk], True)
            for ck, ce in ENT.items():
                if not any(f["type"] == "ref" and f["ref"] == key and f.get("cascade") for f in ce["fields"]):
                    continue
                for parent, _ in ROLLUP_PARENTS.get(ck, []):
                    if parent != key:
                        for (pid,) in conn.execute(select(TABLES[parent].c.id)).all():
                            recompute(conn, parent, pid, False)
    except IntegrityError:
        raise HttpError(409, f"Cannot delete this {entity['singular'].lower()}: other records still depend on it.")
    events.publish(key)
    return {"deleted": True}
