"""KPI cards and charts. Aggregated in SQL; month buckets grouped in Python so SQLite and PostgreSQL behave alike."""
from sqlalchemy import func, select

from .crud import title_of
from .database import TABLES, engine
from .registry import BP, ENT

_FN = {"sum": func.sum, "avg": func.avg, "min": func.min, "max": func.max}


def _num(v):
    return round(float(v or 0), 2)


def _filters(tbl, flt):
    out = []
    for k, v in (flt or {}).items():
        col = tbl.c[k]
        out.append(col.in_(v) if isinstance(v, list) else col == v)
    return out


def build():
    kpis, charts = [], []
    with engine.connect() as conn:
        for k in BP["dashboard"]["kpis"]:
            t = TABLES[k["entity"]]
            expr = func.count() if k["agg"] == "count" else _FN[k["agg"]](t.c[k["field"]])
            v = conn.execute(select(expr).select_from(t).where(*_filters(t, k["filter"]))).scalar()
            kpis.append({"label": k["label"], "format": k["format"], "value": _num(v)})
        for c in BP["dashboard"]["charts"]:
            e = ENT[c["entity"]]
            t = TABLES[c["entity"]]
            gf = e["fmap"][c["group_by"]]
            fmt = "number" if c["agg"] == "count" else ("money" if e["fmap"][c["field"]]["type"] == "money" else "number")
            data = []
            if c.get("bucket"):
                cols = [t.c[c["group_by"]]] + ([] if c["agg"] == "count" else [t.c[c["field"]]])
                rows = conn.execute(select(*cols).where(t.c[c["group_by"]].is_not(None), *_filters(t, c["filter"]))).all()
                groups: dict[str, list[float]] = {}
                for r in rows:
                    groups.setdefault(str(r[0])[:7], []).append(1.0 if c["agg"] == "count" else float(r[1] or 0))
                agg = {"count": len, "sum": sum, "avg": lambda a: sum(a) / len(a), "min": min, "max": max}[c["agg"]]
                data = [{"key": k, "label": k, "value": _num(agg(v))} for k, v in sorted(groups.items())]
            else:
                expr = func.count() if c["agg"] == "count" else _FN[c["agg"]](t.c[c["field"]])
                rows = conn.execute(select(t.c[c["group_by"]], expr).where(t.c[c["group_by"]].is_not(None), *_filters(t, c["filter"])).group_by(t.c[c["group_by"]])).all()
                for k, v in rows:
                    label = str(k)
                    if gf["type"] == "ref":
                        rt = TABLES[gf["ref"]]
                        tr = conn.execute(select(rt).where(rt.c.id == k)).mappings().first()
                        label = title_of(ENT[gf["ref"]], dict(tr)) if tr else f"#{k}"
                    elif gf["type"] == "bool":
                        label = "Yes" if k else "No"
                    data.append({"key": k, "label": label, "value": _num(v)})
                data.sort(key=lambda d: -d["value"])
            charts.append({"title": c["title"], "type": c["type"], "bucket": c.get("bucket"), "format": fmt, "data": data[:14]})
    return {"kpis": kpis, "charts": charts}
