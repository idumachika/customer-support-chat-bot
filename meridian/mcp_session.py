"""Async MCP session factory using Streamable HTTP (official SDK)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, AsyncIterator

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

if TYPE_CHECKING:
    from meridian.config import Settings


@asynccontextmanager
async def mcp_client_session(settings: "Settings") -> AsyncIterator[ClientSession]:
    """Open an initialized MCP ``ClientSession`` for the configured server."""
    connect_timeout = min(settings.request_timeout_sec, 30.0)
    read_timeout = max(settings.request_timeout_sec * 2, 120.0)
    t = httpx.Timeout(
        connect=connect_timeout,
        read=read_timeout,
        write=settings.request_timeout_sec,
        pool=settings.request_timeout_sec,
    )
    async with httpx.AsyncClient(timeout=t) as http_client:
        async with streamable_http_client(
            settings.mcp_server_url,
            http_client=http_client,
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session
