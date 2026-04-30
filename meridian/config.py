"""Environment-driven configuration (no secrets in code)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    """Application settings loaded once per process."""

    mcp_server_url: str
    openai_api_key: str
    # When set, use an OpenAI-compatible API (OpenRouter, Azure OpenAI, local vLLM, etc.).
    openai_base_url: str | None
    openai_model: str
    max_tool_rounds: int
    request_timeout_sec: float

    @classmethod
    def from_env(cls) -> Settings:
        mcp = os.environ.get(
            "MCP_SERVER_URL",
            "https://order-mcp-74afyau24q-uc.a.run.app/mcp",
        ).rstrip("/")
        key = os.environ.get("OPENAI_API_KEY", "")
        base = (os.environ.get("OPENAI_BASE_URL") or "").strip()
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        rounds = int(os.environ.get("MAX_TOOL_ROUNDS", "12"))
        timeout = float(os.environ.get("MCP_HTTP_TIMEOUT_SEC", "60"))
        return cls(
            mcp_server_url=mcp,
            openai_api_key=key,
            openai_base_url=base or None,
            openai_model=model,
            max_tool_rounds=max(1, min(rounds, 32)),
            request_timeout_sec=timeout,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
