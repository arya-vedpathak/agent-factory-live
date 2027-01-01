"""Studio tests: blueprints, seed data, project assembly, pipeline and API (no network, temp storage)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio import env as studio_env, memory, pipeline  # noqa: E402
from studio.blueprints import DOMAINS, build_from_domains, match_domains, normalize_blueprint  # noqa: E402
from studio.seeds import generate_seed  # noqa: E402


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "DB_PATH", tmp_path / "mem.db")
    monkeypatch.setattr(pipeline, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(pipeline.llm, "available", lambda: False)  # force the deterministic path
    return tmp_path


def test_every_domain_normalizes_without_losses():
    for key, d in DOMAINS.items():
        raw = {k: d[k] for k in ("entities", "dashboard", "brand", "name", "tagline")}
        bp = normalize_blueprint(raw)
        assert [len(e["fields"]) for e in bp["entities"]] == [len(e["fields"]) for e in raw["entities"]], key


def test_domain_matching():
    assert match_domains("property management software")[0][0] == "realestate"
    assert match_domains("billing and invoicing")[0][0] == "billing"
    assert match_domains("zzz qqq") == []


def test_seed_is_deterministic():
    bp, _ = build_from_domains("billing")
    assert generate_seed(bp) == generate_seed(bp)


def test_env_parser_handles_bom_and_quotes():
    parsed = studio_env.parse_env('﻿GROQ_API_KEY="abc"\r\nGROQ_MODEL=m # c\n#x\n')
    assert parsed == {"GROQ_API_KEY": "abc", "GROQ_MODEL": "m"}


@pytest.mark.parametrize("backend", ["fastapi", "express"])
def test_generate_and_refine(sandbox, backend):
    r = pipeline.generate("Build a property management system", {"backend": backend})
    assert r["decision"]["generated"]["backend_key"] == backend
    assert r["tests"]["status"] == "passed"
    root = sandbox / "outputs" / r["project_id"]
    for name in ("README.md", "main.py", "requirements.txt", "project_spec.json", "Dockerfile", "blueprint.json", "static/index.html"):
        assert (root / name).is_file(), name
    r2 = pipeline.refine(r["history_id"], "add a gst_number field to tenants")
    assert r2["version"] == 2 and r2["project_id"] == r["project_id"]
    assert any(f["name"] == "gst_number" for e in r2["blueprint"]["entities"] if e["key"] == "tenants" for f in e["fields"])


def test_memory_facts_and_similarity(sandbox):
    memory.add_fact("Always use USD currency")
    r = pipeline.generate("Build a billing system")
    assert r["blueprint"]["brand"]["currency"] == "USD"
    assert memory.similar_projects("billing invoices")[0]["history_id"] == r["history_id"]


def test_unknown_domain_falls_back_honestly(sandbox):
    r = pipeline.generate("tool to manage my pet grooming salon appointments")
    assert r["domains"] == [] and r["blueprint"]["entities"]
