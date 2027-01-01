"""Compact field DSL:  name:type[(arg)][flags][=default][@formula | #rollup]
arg = enum options a|b|c or ref target; flags: * required, s searchable, u unique, c cascade-delete (b accepted/ignored);
@expr = row formula (@quantity*unit_price); #agg(entity.fk.field) = roll-up of child rows."""
from __future__ import annotations

import re

from .schema import labelize, singularize

_FIELD_RE = re.compile(
    r"^(?P<name>[a-z][a-z0-9_]*):(?P<type>[a-z]+)(?:\((?P<arg>[^)]*)\))?\s*(?P<flags>[*subc]*)\s*"
    r"(?:=(?P<default>[^@#]*))?(?:@(?P<formula>.+)|#(?P<rollup>.+))?$"
)
_ROLL_RE = re.compile(r"^(?P<agg>[a-z]+)\((?P<entity>[a-z0-9_]+)\.(?P<fk>[a-z0-9_]+)(?:\.(?P<field>[a-z0-9_]+))?\)$")


def F(spec: str) -> dict:
    m = _FIELD_RE.match(spec.strip())
    if not m:
        raise ValueError(f"Bad field spec: {spec!r}")
    d = m.groupdict()
    flags = d["flags"] or ""
    field: dict = {"name": d["name"], "type": d["type"], "required": "*" in flags, "searchable": "s" in flags, "unique": "u" in flags,
                   "badge": d["type"] == "enum", "cascade": "c" in flags}
    if d["type"] == "enum":
        field["options"] = [o.strip() for o in (d["arg"] or "").split("|") if o.strip()]
    if d["type"] == "ref":
        field["ref"] = d["arg"]
    if d["default"] not in (None, ""):
        field["default"] = d["default"]
    if d["formula"]:
        field["formula"] = d["formula"].strip()
    if d["rollup"]:
        rm = _ROLL_RE.match(d["rollup"].strip())
        if not rm:
            raise ValueError(f"Bad rollup in {spec!r}")
        field["rollup"] = dict(rm.groupdict())
    return field


def E(key, fields, *, group="General", icon="box", title=None, list_cols=None, kanban=None, sort="-id", label=None, singular=None) -> dict:
    ent = {"key": key, "label": label or labelize(key), "singular": singular or labelize(singularize(key)), "icon": icon, "group": group,
           "fields": [F(f) for f in fields], "sort": sort}
    if title:
        ent["title_field"] = title
    if list_cols:
        ent["list"] = list_cols
    if kanban:
        ent["kanban"] = kanban
    return ent


def K(label, entity, agg="count", field=None, flt=None, fmt="number") -> dict:
    return {"label": label, "entity": entity, "agg": agg, "field": field, "filter": flt or {}, "format": fmt}


def C(title, entity, group_by, ctype="bar", agg="count", field=None, flt=None) -> dict:
    return {"title": title, "entity": entity, "group_by": group_by, "type": ctype, "agg": agg, "field": field, "filter": flt or {}}


def R(entity, title=None, limit=5) -> dict:
    return {"entity": entity, "title": title or f"Recent {labelize(entity).lower()}", "limit": limit}
