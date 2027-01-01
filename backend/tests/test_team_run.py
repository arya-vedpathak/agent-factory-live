"""Team accounts, the run helper, the Unsloth client and the Landing Page & Conversion engine."""
import os
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import llm, runner, seeds, team  # noqa: E402
from studio.blueprints import build_from_domains, match_domains  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(team, "DB_PATH", tmp_path / "team.db")
    monkeypatch.setattr(team, "SECRET_FILE", tmp_path / ".secret")
    monkeypatch.setenv("TEAM_AUTH", "on")
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/ping")
    def ping():
        return {"pong": True}

    @app.post("/api/generate")
    def generate():
        return {"requirements": {"project_name": "Demo Tool"}, "build": {"project_id": "demo_tool"}}

    team.install(app)
    return TestClient(app)


def signup(c, name, email):
    r = c.post("/api/team/signup", json={"name": name, "email": email, "password": "secret1"})
    assert r.status_code == 200, r.text
    return r.json()


def test_login_gate_and_token_in_query(client):
    assert client.get("/api/health").status_code == 200  # public
    assert client.get("/api/ping").status_code == 401
    token = signup(client, "Arya", "arya@example.com")["token"]
    assert client.get("/api/ping", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get(f"/api/ping?token={token}").status_code == 200  # iframes and downloads
    assert client.get("/api/ping", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_signup_login_rules(client):
    signup(client, "Arya", "arya@example.com")
    assert client.post("/api/team/signup", json={"name": "Again", "email": "ARYA@example.com", "password": "secret1"}).status_code == 409
    assert client.post("/api/team/signup", json={"name": "Bad", "email": "not-an-email", "password": "secret1"}).status_code == 400
    assert client.post("/api/team/login", json={"email": "arya@example.com", "password": "wrong"}).status_code == 401
    ok = client.post("/api/team/login", json={"email": "Arya@Example.com", "password": "secret1"})
    assert ok.status_code == 200 and ok.json()["user"]["name"] == "Arya"


def test_everyone_sees_who_built_what(client):
    a = signup(client, "Arya", "arya@example.com")["token"]
    b = signup(client, "Riya", "riya@example.com")["token"]
    assert client.post("/api/generate", headers={"Authorization": f"Bearer {b}"}).status_code == 200
    seen = client.get("/api/team/activity", headers={"Authorization": f"Bearer {a}"}).json()["activity"]  # Arya reads Riya's work
    assert any(x["user_name"] == "Riya" and x["action"].startswith("generated") and x["project_name"] == "Demo Tool" for x in seen)
    members = {m["name"]: m for m in client.get("/api/team/members", headers={"Authorization": f"Bearer {a}"}).json()["members"]}
    assert members["Riya"]["projects"] == 1 and members["Arya"]["projects"] == 0
    only_riya = client.get(f"/api/team/activity?user_id={members['Riya']['id']}", headers={"Authorization": f"Bearer {a}"}).json()["activity"]
    assert only_riya and all(x["user_name"] == "Riya" for x in only_riya)


def test_team_auth_can_be_switched_off(client, monkeypatch):
    monkeypatch.setenv("TEAM_AUTH", "off")
    assert client.get("/api/ping").status_code == 200


def test_runner_rejects_bad_input_and_runs_scripts(tmp_path, monkeypatch):
    out = tmp_path / "outputs"
    (out / "starter").mkdir(parents=True)
    (out / "starter" / "main.py").write_text("print('hello from the starter')\n")
    (out / "empty").mkdir()
    monkeypatch.setattr(runner, "OUTPUTS", out)
    monkeypatch.setattr(runner, "RUNS", out / "_runs")
    with pytest.raises(ValueError):
        runner.start("../etc")
    with pytest.raises(FileNotFoundError):
        runner.start("missing")
    with pytest.raises(ValueError):
        runner.start("empty")
    assert runner.start("starter")["kind"] == "script"
    for _ in range(50):
        st = runner.status("starter")
        if st["status"] not in ("installing", "starting"):
            break
        time.sleep(0.2)
    assert st["status"] == "finished" and "hello from the starter" in st["output"]
    with pytest.raises(ValueError):
        runner.verify("starter")  # only running servers can be verified


def test_unsloth_client_settings_and_json_repair(monkeypatch):
    monkeypatch.setenv("UNSLOTH_API_KEY", "sk-unsloth-test")
    monkeypatch.delenv("UNSLOTH_BASE_URL", raising=False)
    monkeypatch.delenv("UNSLOTH_MODEL", raising=False)
    cfg = llm.config()
    monkeypatch.setattr(llm, "reachable", lambda max_age=20.0: True)
    assert cfg["model"] == "gemma-4-E2B-it-GGUF" and cfg["base"] == "http://localhost:8888/v1" and llm.available()
    monkeypatch.setenv("UNSLOTH_BASE_URL", "http://127.0.0.1:9999")
    assert llm.config()["base"] == "http://127.0.0.1:9999/v1"
    assert llm._extract_json('<think>hmm</think>```json\n{"a": 1,}\n```') == {"a": 1}
    assert llm._extract_json("no json here") is None
    assert "sk-unsloth" not in str(llm.status())  # the key is never exposed


def test_unsloth_down_is_detected_fast(monkeypatch):
    import time
    monkeypatch.setenv("UNSLOTH_API_KEY", "sk-unsloth-test")
    monkeypatch.setenv("UNSLOTH_BASE_URL", "http://127.0.0.1:1")
    llm._REACH.update(at=0.0, base="")
    t = time.time()
    assert llm.available() is False and time.time() - t < 3.5  # builds fall back to blueprints instead of waiting


def test_unsloth_unreachable_message_is_clear(monkeypatch):
    monkeypatch.setenv("UNSLOTH_API_KEY", "sk-unsloth-test")
    monkeypatch.setenv("UNSLOTH_BASE_URL", "http://127.0.0.1:1")
    res, err = llm.chat_json("s", "u", timeout=2)
    assert res is None and "Cannot reach Unsloth Studio" in err


def test_conversion_engine_domain_and_realistic_seed():
    assert match_domains("Agentic Landing Page & Conversion Optimization Engine")[0][0] == "cro"
    bp, keys = build_from_domains("Agentic Landing Page & Conversion Optimization Engine", ["cro"], None)
    assert {"sites", "pages", "diagnoses", "variants", "experiments", "experiment_arms", "leads", "agent_runs", "publish_controls"} <= {e["key"] for e in bp["entities"]}
    data = seeds.generate_seed(bp)
    for arm in data["experiment_arms"]:
        assert arm["conversions"] <= arm["visitors"] and arm["qualified_leads"] <= arm["conversions"] and arm["cost"] < arm["revenue"]
    for step in data["funnel_steps"]:
        assert step["completions"] <= step["visitors"]


# ---------- designs: variety, reference image, safety ----------
from studio import designs, pipeline  # noqa: E402
from studio.blueprints import normalize_blueprint  # noqa: E402

_OPTS = {"platform": "auto", "backend": "auto", "domains": [], "currency": "", "color": "", "app_name": "", "use_ai": False, "demo_data": True}


def _design_for(name, **extra):
    return pipeline.preview("hotel booking system", {**_OPTS, "app_name": name, **extra})["blueprint"]["design"]


def test_each_project_gets_its_own_look_but_a_rebuild_keeps_it():
    names = ["Stayly", "Threadly", "CarePoint", "Acme Billing", "LearnHub", "Nestora", "Orbit CRM", "Pulse HR", "Zen Desk", "Bolt ERP"]
    looks = {_design_for(n)["preset"] for n in names}
    assert len(looks) >= 4  # not one UI for everything
    assert _design_for("Stayly") == _design_for("Stayly")  # stable for the same project


def test_chosen_style_and_tweaks_win_over_auto():
    d = _design_for("Stayly", design="midnight", design_tweaks={"layout": "floating", "radius": "round", "card": "glass"})
    assert d["preset"] == "midnight" and d["mode"] == "dark" and d["layout"] == "floating" and d["card"] == "glass" and d["vars"]["--radius"] == "20px"
    assert _design_for("Stayly", design="paper")["layout"] == "topnav"


def test_reference_image_numbers_become_a_design():
    ref = {"bg": "#0b0f1a", "surface": "#141b2e", "accent": "#8b5cf6", "palette": ["#8b5cf6", "#ec4899"], "layout": "floating", "side_bg": "#1b2238", "mode": "dark"}
    bp = pipeline.preview("hotel booking system", {**_OPTS, "design": "reference", "design_ref": ref})["blueprint"]
    assert bp["design"]["source"] == "reference" and bp["design"]["layout"] == "floating" and bp["design"]["mode"] == "dark"
    assert bp["brand"]["color"] == "#8b5cf6"  # the picture's accent becomes the brand colour
    assert bp["design"]["vars"]["--c1"] == "#ec4899" and bp["design"]["vars"]["--side-bg"] == "#1b2238"
    chosen = pipeline.preview("hotel booking system", {**_OPTS, "color": "#0f766e", "design": "reference", "design_ref": ref})["blueprint"]
    assert chosen["brand"]["color"] == "#0f766e"  # an explicit colour still wins
    junk = pipeline.preview("hotel booking system", {**_OPTS, "design": "reference", "design_ref": {"bg": "red", "accent": "javascript:1", "layout": "x"}})["blueprint"]
    assert junk["design"]["layout"] == "sidebar"  # nonsense falls back to safe defaults


def test_design_cannot_inject_css_and_old_blueprints_are_unchanged():
    evil = designs.sanitize({"vars": {"--bg": "#ffffff", "--card": "#ffffff", "--text": "#000000", "--line": "url(http://evil)", "--x": "red", "--c0": "expression(alert(1))"}, "layout": "weird"})
    assert set(evil["vars"]) == {"--bg", "--card", "--text"} and evil["layout"] == "sidebar"
    assert designs.sanitize({"vars": {"--bg": "#ffffff"}}) is None  # incomplete designs are dropped
    bp, _ = build_from_domains("crm", ["crm"], None)
    assert "design" not in normalize_blueprint({**bp, "design": None})


def test_run_copies_live_outside_the_backend_folder():
    """uvicorn --reload watches the backend folder; runs written there would restart the factory and kill the running app."""
    backend = Path(__file__).resolve().parents[1]
    assert backend not in runner.RUNS.resolve().parents and runner.RUNS.resolve() != backend
