"""Python (FastAPI + SQLAlchemy) backend files. Blueprint-driven runtime, no per-entity code generation needed."""
from __future__ import annotations

from pathlib import Path

RUNTIME = Path(__file__).resolve().parent / "runtime_fastapi"
FILES = ["main.py", "requirements.txt", "core/__init__.py", "core/config.py", "core/registry.py", "core/events.py", "core/computed.py", "core/database.py",
         "core/auth.py", "core/crud.py", "core/dashboard.py", "core/seed.py", "core/scraper.py", "tests/test_scraper.py", "tests/conftest.py", "tests/test_api.py"]


def emit_fastapi(bp: dict) -> dict[str, str]:
    return {name: (RUNTIME / name).read_text(encoding="utf-8") for name in FILES}
