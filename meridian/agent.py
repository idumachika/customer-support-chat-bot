"""OpenAI tool-calling loop against an MCP ``ClientSession``."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp import ClientSession
from openai import APIError, AsyncOpenAI, RateLimitError

from meridian.config import Settings
from meridian.prompts import MERIDIAN_SYSTEM
from meridian.tool_format import mcp_tools_to_openai, tool_result_to_assistant_text

logger = logging.getLogger(__name__)


class AgentError(Exception):
    """User-visible agent failure."""


def _redact_tool_args(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive keys before logging."""
    if name != "verify_customer_pin":
        return arguments
    out = dict(arguments)
    if "pin" in out:
        out["pin"] = "***"
    return out


async def run_support_turn(
    session: ClientSession,
    settings: Settings,
    conversation: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """
    Run one assistant turn: OpenAI may call MCP tools until it returns final text.

    ``conversation`` is OpenAI-style messages without ``system`` — typically ends with the \
    latest ``user`` message.

    Returns ``(assistant_reply_text, full_openai_history_without_system)`` including any \
    ``tool`` messages from this turn.
    """
    if not settings.openai_api_key:
        raise AgentError(
            "OPENAI_API_KEY is not set. Configure it in the environment (e.g. Space secrets)."
        )

    listed = await session.list_tools()
    openai_tools = mcp_tools_to_openai(listed.tools)

    client_kw: dict[str, Any] = {"api_key": settings.openai_api_key}
    if settings.openai_base_url:
        client_kw["base_url"] = settings.openai_base_url
    client = AsyncOpenAI(**client_kw)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": MERIDIAN_SYSTEM},
        *_sanitize_history(conversation),
    ]

    rounds = 0
    while rounds < settings.max_tool_rounds:
        rounds += 1
        try:
            completion = await client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                tools=openai_tools if openai_tools else None,
                temperature=0.3,
            )
        except RateLimitError as e:
            logger.warning("OpenAI rate limit: %s", e)
            raise AgentError("The assistant is temporarily busy. Please try again shortly.") from e
        except APIError as e:
            logger.exception("OpenAI API error")
            raise AgentError("The AI service returned an error. Please try again.") from e

        choice = completion.choices[0]
        msg = choice.message

        assistant_msg: dict[str, Any] = {
            "role": "assistant",
            "content": msg.content,
        }
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments or "{}",
                    },
                }
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls:
            text = (msg.content or "").strip()
            out = text or "I could not produce a reply."
            return out, messages[1:]

        for tc in msg.tool_calls:
            name = tc.function.name
            raw_args = tc.function.arguments or "{}"
            try:
                args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                args = {}
            logger.info("MCP tool call %s %s", name, _redact_tool_args(name, args))

            try:
                result = await session.call_tool(name, args)
            except Exception as e:
                logger.exception("MCP call_tool failed for %s", name)
                err_text = json.dumps({"error": str(e), "tool": name})
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": err_text,
                    }
                )
                continue

            if result.isError:
                text = tool_result_to_assistant_text(result.content)
                payload = text or "Tool reported an error."
            else:
                payload = tool_result_to_assistant_text(result.content)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": payload,
                }
            )

    raise AgentError(
        "Too many tool steps for one message. Please narrow your question and try again."
    )


def _sanitize_history(conversation: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pass through user/assistant/tool messages; skip malformed tool rows."""
    out: list[dict[str, Any]] = []
    for m in conversation:
        role = m.get("role")
        if role not in ("user", "assistant", "tool"):
            continue
        if role == "tool" and not m.get("tool_call_id"):
            continue
        out.append(m)
    return out
