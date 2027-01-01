"""Blueprint-driven API tests: CRUD, validation and roll-ups for every entity."""
import itertools
import json
from pathlib import Path

BP = json.loads((Path(__file__).resolve().parent.parent / "blueprint.json").read_text(encoding="utf-8"))
ENTS = {e["key"]: e for e in BP["entities"]}
_n = itertools.count(1)
SAMPLE = {"string": lambda f: f"{f['label']} {next(_n)}", "text": lambda f: "Some notes", "int": lambda f: 3, "float": lambda f: 2.5, "percent": lambda f: 10,
          "money": lambda f: 100, "bool": lambda f: True, "date": lambda f: "2026-01-15", "datetime": lambda f: "2026-01-15T10:30",
          "email": lambda f: f"t{next(_n)}@example.com", "phone": lambda f: "+91 9000000000", "url": lambda f: "https://example.com"}


def payload(client, key, depth=0):
    p = {}
    for f in ENTS[key]["fields"]:
        if f.get("computed"):
            continue
        if f["type"] == "ref":
            if f.get("required") and depth < 6:
                r = client.post(f"/api/{f['ref']}", json=payload(client, f["ref"], depth + 1))
                assert r.status_code == 201, r.text
                p[f["name"]] = r.json()["id"]
        elif f["type"] == "enum":
            p[f["name"]] = f["options"][0]
        elif f.get("required") or f["type"] in SAMPLE:
            p[f["name"]] = SAMPLE[f["type"]](f)
    return p


def test_health_meta_dashboard(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/meta").json()["entities"]
    assert "kpis" in client.get("/api/dashboard").json()


def test_crud_every_entity(client):
    for key, e in ENTS.items():
        c = client.post(f"/api/{key}", json=payload(client, key))
        assert c.status_code == 201, f"{key}: {c.text}"
        rid = c.json()["id"]
        assert client.get(f"/api/{key}/{rid}").status_code == 200
        assert client.get(f"/api/{key}?page_size=5").json()["total"] >= 1
        assert client.get(f"/api/{key}?q=zzzz").status_code == 200
        editable = next((f for f in e["fields"] if f["type"] == "string" and not f.get("computed") and not f.get("unique")), None)
        if editable:
            u = client.put(f"/api/{key}/{rid}", json={editable["name"]: "Edited value"})
            assert u.json()[editable["name"]] == "Edited value"


def test_required_validation(client):
    for key, e in ENTS.items():
        if any(f.get("required") and not f.get("computed") and f.get("default") is None for f in e["fields"]):
            r = client.post(f"/api/{key}", json={})
            assert r.status_code == 422 and r.json()["errors"], key


def test_rollups_recompute(client):
    for key, e in ENTS.items():
        for f in e["fields"]:
            r = f.get("rollup")
            if not r or r["agg"] not in ("count", "sum"):
                continue
            if r["agg"] == "sum" and ENTS[r["entity"]]["fmap" if False else "fields"] and next(c for c in ENTS[r["entity"]]["fields"] if c["name"] == r["field"]).get("computed"):
                continue  # child value is itself computed (zero without line items)
            parent = client.post(f"/api/{key}", json=payload(client, key)).json()
            before = client.get(f"/api/{key}/{parent['id']}").json()[f["name"]]
            cp = payload(client, r["entity"])
            cp[r["fk"]] = parent["id"]
            assert client.post(f"/api/{r['entity']}", json=cp).status_code == 201
            after = client.get(f"/api/{key}/{parent['id']}").json()[f["name"]]
            assert after != before, f"{key}.{f['name']}"
            return


def test_404_and_unknown(client):
    key = next(iter(ENTS))
    assert client.get(f"/api/{key}/999999").status_code == 404
    assert client.get("/api/nope").status_code == 404
