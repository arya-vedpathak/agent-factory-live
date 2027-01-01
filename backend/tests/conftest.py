"""Existing tests call the API without logging in; the team login gate is switched off for them.
test_team.py switches it back on for its own checks.

Every test runs against a temporary database and output folder, so running the suite never adds
records to your real History / Memory or files to backend/outputs."""
import os

import pytest

os.environ.setdefault("TEAM_AUTH", "off")


@pytest.fixture(autouse=True)
def _isolated_storage(tmp_path, monkeypatch):
    import memory_manager
    import tools.template_manager as template_manager
    import integration.output_manager as output_manager
    from studio import memory, pipeline, team
    out = tmp_path / "outputs"
    out.mkdir()
    db = out / "context_memory.db"
    monkeypatch.setattr(memory_manager, "DB_PATH", db)
    monkeypatch.setattr(template_manager, "OUTPUTS_ROOT", out)
    monkeypatch.setattr(output_manager, "OUTPUTS", out)
    monkeypatch.setattr(output_manager, "ARCHIVES", out / "_archives")
    monkeypatch.setattr(memory, "DB_PATH", db)
    monkeypatch.setattr(team, "DB_PATH", db)
    monkeypatch.setattr(pipeline, "OUTPUTS", out)
    memory_manager.initialize_memory()
    yield
