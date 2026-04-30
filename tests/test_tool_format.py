"""Unit tests for MCP → OpenAI tool schema mapping."""

from __future__ import annotations

from mcp.types import Tool

from meridian.tool_format import mcp_tools_to_openai, tool_result_to_assistant_text


def test_mcp_tools_to_openai_basic():
    tools = [
        Tool(
            name="get_product",
            description="Get product by SKU",
            inputSchema={
                "type": "object",
                "properties": {"sku": {"type": "string"}},
                "required": ["sku"],
            },
        )
    ]
    oai = mcp_tools_to_openai(tools)
    assert len(oai) == 1
    assert oai[0]["type"] == "function"
    assert oai[0]["function"]["name"] == "get_product"
    assert oai[0]["function"]["parameters"]["type"] == "object"
    assert "sku" in oai[0]["function"]["parameters"]["properties"]


def test_tool_result_to_text_from_mcp():
    from mcp.types import TextContent

    text = tool_result_to_assistant_text([TextContent(type="text", text="ok")])
    assert text == "ok"


def test_agent_sanitize_import():
    from meridian.agent import _sanitize_history

    conv = [
        {"role": "user", "content": "hi"},
        {"role": "system", "content": "bad"},
        {"role": "tool", "content": "x"},  # missing id — skipped
        {"role": "tool", "tool_call_id": "1", "content": "t"},
    ]
    out = _sanitize_history(conv)
    assert len(out) == 2
    assert out[0]["role"] == "user"
    assert out[1]["role"] == "tool"
