"""Config loading tests."""

from __future__ import annotations

import os

from meridian.config import Settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("MCP_SERVER_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.delenv("MAX_TOOL_ROUNDS", raising=False)
    monkeypatch.delenv("MCP_HTTP_TIMEOUT_SEC", raising=False)

    s = Settings.from_env()
    assert "order-mcp" in s.mcp_server_url
    assert s.openai_base_url is None
    assert s.openai_model == "gpt-4o-mini"
    assert s.max_tool_rounds >= 1
