"""Thin wrapper around the Claude API with forced JSON output via tool use.

The LLM never writes text that ends up in the video as a quote: it only returns IDs of
sentences/words that exist in the transcript, plus editorial titles/summaries/reasons.
All IDs are validated by the caller.
"""
from __future__ import annotations

import base64
import logging
from pathlib import Path

from . import config

log = logging.getLogger("studio.llm")


def available() -> bool:
    if not config.LLM_ENABLED:
        return False
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def call_tool(system: str, user_content, tool_name: str, schema: dict, max_tokens: int = 8000) -> dict:
    import anthropic

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=max_tokens,
        system=system,
        tools=[{"name": tool_name, "description": "Submit the structured result.", "input_schema": schema}],
        tool_choice={"type": "tool", "name": tool_name},
        messages=[{"role": "user", "content": user_content}],
    )
    for block in msg.content:
        if block.type == "tool_use":
            return block.input
    raise RuntimeError("LLM returned no structured output")


def image_block(path: Path) -> dict:
    data = base64.b64encode(Path(path).read_bytes()).decode()
    mt = "image/png" if str(path).endswith(".png") else "image/jpeg"
    return {"type": "image", "source": {"type": "base64", "media_type": mt, "data": data}}
