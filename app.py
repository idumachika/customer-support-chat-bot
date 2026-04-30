"""
Gradio chat UI for the Meridian customer support bot (MCP + OpenAI).
Run locally: ``python app.py`` or use :file:`Dockerfile` / Hugging Face Spaces.
"""

from __future__ import annotations

import builtins
import logging
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    # Load `.env` from the project folder, not the shell's current working directory.
    _ENV_FILE = Path(__file__).resolve().parent / ".env"
    load_dotenv(_ENV_FILE)
except ImportError:
    pass

import gradio as gr

from meridian.agent import AgentError, run_support_turn
from meridian.config import get_settings
from meridian.mcp_session import mcp_client_session

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


INTRO_MD = """
### Meridian Electronics — Support (demo)

Ask about **products**, **stock**, **orders**, or **sign-in** with your account email and PIN.

This assistant uses Meridian’s **order MCP service** and **GPT-4o-mini** for low per-conversation cost.
"""


_BEG = getattr(builtins, "BaseExceptionGroup", None)


def _agent_error_from_group(exc: BaseException) -> AgentError | None:
    """Find ``AgentError`` inside nested ``ExceptionGroup`` (MCP transport teardown)."""
    if isinstance(exc, AgentError):
        return exc
    if _BEG is not None and isinstance(exc, _BEG):
        for sub in exc.exceptions:
            found = _agent_error_from_group(sub)
            if found is not None:
                return found
    return None


async def chat_reply(
    message: str,
    history: list[dict],
    oai_state: list[dict],
) -> tuple[list[dict], list[dict], str]:
    """Append user message, call agent, return updated chat and OpenAI history."""
    if not (message or "").strip():
        return history, oai_state, ""

    settings = get_settings()
    user_content = message.strip()
    new_oai = [*oai_state, {"role": "user", "content": user_content}]

    if not settings.openai_api_key.strip():
        reply = (
            "OPENAI_API_KEY is not set. Create a `.env` file in the project folder "
            "with `OPENAI_API_KEY=sk-...` (see `.env.example`), or run "
            "`export OPENAI_API_KEY=sk-...`, then restart the app."
        )
        new_oai = [
            *oai_state,
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": reply},
        ]
    else:
        try:
            async with mcp_client_session(settings) as session:
                reply, new_oai = await run_support_turn(session, settings, new_oai)
        except AgentError as e:
            reply = str(e)
        except BaseException as e:
            inner = _agent_error_from_group(e)
            if inner is not None:
                reply = str(inner)
            elif isinstance(e, Exception):
                logger.exception("Unhandled error in chat_reply")
                reply = "Something went wrong on our side. Please try again."
            else:
                raise

    history = history or []
    history = [
        *history,
        {"role": "user", "content": user_content},
        {"role": "assistant", "content": reply},
    ]
    return history, new_oai, ""


def clear_session():
    return [], [], ""


def build_demo():
    with gr.Blocks(title="Meridian Support") as demo:
        gr.Markdown(INTRO_MD)
        openai_state = gr.State([])
        chat = gr.Chatbot(label="Meridian", height=440)
        msg = gr.Textbox(
            label="Message",
            placeholder="e.g. Show monitors in stock, or I need to verify my account…",
            lines=2,
        )
        with gr.Row():
            go = gr.Button("Send", variant="primary")
            clr = gr.Button("Clear conversation")

        go.click(chat_reply, [msg, chat, openai_state], [chat, openai_state, msg])
        msg.submit(chat_reply, [msg, chat, openai_state], [chat, openai_state, msg])
        clr.click(clear_session, None, [chat, openai_state, msg])
    return demo


demo = build_demo()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    host = os.environ.get("HOST", "0.0.0.0")
    demo.queue(default_concurrency_limit=5).launch(
        server_name=host,
        server_port=port,
        theme=gr.themes.Soft(primary_hue="slate"),
    )
