"""Map MCP tool definitions to OpenAI Chat Completions tool format."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import Tool


def mcp_tools_to_openai(tools: list[Tool]) -> list[dict[str, Any]]:
    """Convert MCP ``Tool`` list to OpenAI ``tools`` parameter items."""
    out: list[dict[str, Any]] = []
    for t in tools:
        raw_schema = t.inputSchema
        if hasattr(raw_schema, "model_dump"):
            schema_dict = raw_schema.model_dump(exclude_none=True)
        elif isinstance(raw_schema, dict):
            schema_dict = raw_schema
        else:
            schema_dict = {"type": "object"}
        params = _normalize_json_schema(schema_dict)
        out.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": (t.description or "").strip() or f"Call {t.name}",
                    "parameters": params,
                },
            }
        )
    return out


def _normalize_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Ensure a JSON Schema object OpenAI accepts; drop null-only unions edge cases."""
    if schema.get("type") != "object":
        return {"type": "object", "properties": {}, "additionalProperties": False}
    # Deep copy via JSON round-trip for safety
    raw = json.dumps(schema)
    data = json.loads(raw)
    return data


def tool_result_to_assistant_text(content_blocks: list[Any]) -> str:
    """Flatten MCP tool result content to a single string for the model."""
    parts: list[str] = []
    for block in content_blocks:
        t = getattr(block, "type", None)
        if t == "text":
            parts.append(getattr(block, "text", "") or "")
        else:
            text = getattr(block, "text", None)
            if text:
                parts.append(str(text))
            else:
                parts.append(str(block))
    return "\n".join(parts).strip() or "(empty tool result)"
