"""Agent Factory Studio — blueprint-driven software generation, live preview and memory.

Everything here is additive: it sits next to agents/ tools/ orchestrator/ and changes none of them.
It is mounted by one guarded hook at the bottom of app.py.
"""
STUDIO_VERSION = "2.0.0"


def mount(app) -> bool:
    """Attach the Studio API to an existing FastAPI app. Safe: any import problem is reported, never raised,
    so the original Agent Factory keeps working even if the Studio cannot load."""
    try:
        from .env import ensure_env
        ensure_env()
        from .api import router
        app.include_router(router)
        from . import team
        team.install(app)
        return True
    except Exception as exc:  # pragma: no cover
        print(f"[studio] not mounted: {exc}")
        return False
