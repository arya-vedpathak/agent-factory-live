"""Node.js (Express + knex) backend files. The runtime is blueprint-driven, so no per-entity code is needed."""
from __future__ import annotations

from pathlib import Path

RUNTIME = Path(__file__).resolve().parent / "runtime_express"
FILES = ["server.js", "package.json", "lib/config.js", "lib/db.js", "lib/registry.js", "lib/computed.js", "lib/events.js", "lib/schema.js",
         "lib/auth.js", "lib/crud.js", "lib/dashboard.js", "lib/seed.js", "lib/scraper.js", "test/scraper.test.js", "test/api.test.js"]


def emit_express(bp: dict) -> dict[str, str]:
    files = {name: (RUNTIME / name).read_text(encoding="utf-8") for name in FILES}
    files["package.json"] = files["package.json"].replace("generated-app", bp["key"].replace("_", "-"))
    return files
