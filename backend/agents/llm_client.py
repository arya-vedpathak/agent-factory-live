"""LLM access for the classic factory agents.
The provider is now Unsloth Studio (OpenAI-compatible, model gemma-4-E2B-it-GGUF). The function name `groq_json` is kept
only so the existing agents/editor imports keep working - it no longer talks to Groq."""
from __future__ import annotations


def llm_json(system_prompt: str, user_prompt: str):
    """Return parsed JSON from Unsloth, or None if unavailable/unparseable (callers use a deterministic fallback)."""
    try:
        from studio import llm
        if not llm.available():
            return None
        parsed, _err = llm.chat_json(system_prompt, user_prompt, max_tokens=2500, timeout=120)
        return parsed
    except Exception:
        return None


groq_json = llm_json
