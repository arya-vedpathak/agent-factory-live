"""Loads blueprint.json once and exposes lookup tables."""
import json
from .config import ROOT

BP = json.loads((ROOT / "blueprint.json").read_text(encoding="utf-8"))
ENT = {}
for _e in BP["entities"]:
    ENT[_e["key"]] = {**_e, "fmap": {f["name"]: f for f in _e["fields"]}}
# child entity -> [(parent entity, field name)] for roll-ups
ROLLUP_PARENTS: dict[str, list[tuple[str, str]]] = {}
for _p in BP["entities"]:
    for _f in _p["fields"]:
        if _f.get("rollup"):
            ROLLUP_PARENTS.setdefault(_f["rollup"]["entity"], []).append((_p["key"], _f["name"]))
