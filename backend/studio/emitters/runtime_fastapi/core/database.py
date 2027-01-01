"""SQLAlchemy Core tables generated from blueprint.json (SQLite for development, PostgreSQL in production)."""
from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer, MetaData, String, Table, Text, create_engine, event, func, Date)
from sqlalchemy.pool import StaticPool

from . import config
from .registry import ENT

_is_sqlite = config.DATABASE_URL.startswith("sqlite")
_kwargs = {"future": True, "pool_pre_ping": True}
if _is_sqlite:
    _kwargs["connect_args"] = {"check_same_thread": False}
    if ":memory:" in config.DATABASE_URL:
        _kwargs["poolclass"] = StaticPool
engine = create_engine(config.DATABASE_URL, **_kwargs)
if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _fk_on(conn, _):  # noqa: ANN001
        conn.execute("PRAGMA foreign_keys=ON")

metadata = MetaData()
TABLES: dict[str, Table] = {}


def _order():
    done, out = set(), []
    keys = list(ENT)
    while len(out) < len(keys):
        progressed = False
        for k in keys:
            if k in done:
                continue
            deps = [f["ref"] for f in ENT[k]["fields"] if f["type"] == "ref" and f["ref"] != k]
            if all(d in done for d in deps):
                done.add(k)
                out.append(k)
                progressed = True
        if not progressed:
            for k in keys:
                if k not in done:
                    done.add(k)
                    out.append(k)
    return out


ORDER = _order()
for _key in ORDER:
    cols = [Column("id", Integer, primary_key=True, autoincrement=True),
            Column("created_at", DateTime, server_default=func.now()), Column("updated_at", DateTime, server_default=func.now())]
    for f in ENT[_key]["fields"]:
        t = f["type"]
        if t == "text":
            ct = Text
        elif t == "int":
            ct = Integer
        elif t in ("float", "percent", "money"):
            ct = Float
        elif t == "bool":
            ct = Boolean
        elif t == "date":
            ct = Date
        elif t == "datetime":
            ct = DateTime
        elif t == "ref":
            ondelete = "CASCADE" if f.get("cascade") else ("RESTRICT" if f.get("required") else "SET NULL")
            col = Column(f["name"], Integer, ForeignKey(f"{f['ref']}.id", ondelete=ondelete), nullable=not f.get("required"), index=True)
            cols.append(col)
            continue
        elif t == "url":
            ct = String(500)
        elif t in ("enum", "phone"):
            ct = String(40)
        else:
            ct = String(255)
        cols.append(Column(f["name"], ct, nullable=not (f.get("required") and not f.get("computed") and t != "bool"),
                           unique=bool(f.get("unique")) or None, index=(t in ("enum", "date", "datetime", "bool") and not f.get("unique")) or None))
    TABLES[_key] = Table(_key, metadata, *cols)

users = Table("app_users", metadata, Column("id", Integer, primary_key=True), Column("email", String(255), unique=True, nullable=False),
              Column("name", String(120)), Column("role", String(30), default="admin"), Column("password_hash", String(255), nullable=False),
              Column("created_at", DateTime, server_default=func.now()))


def migrate():
    metadata.create_all(engine)
