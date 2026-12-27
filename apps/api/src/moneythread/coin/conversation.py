"""The messages a question becomes, and the tool calls read back out of the model's reply. No model, no database."""

import datetime as dt
import json
from dataclasses import dataclass

from moneythread.coin import instructions
from moneythread.platform.chat_stream import ToolCalls


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    # None when the model's inputs aren't a whole JSON object (cut off, or a list).
    arguments: dict | None


def opening(
    question: str,
    today: dt.date,
    *,
    page_words: str | None = None,
    earlier: list[tuple[str, str]] | None = None,
) -> list[dict]:
    """The instructions, the earlier turns (question, answer) oldest first, then the question."""
    messages = [{"role": "system", "content": instructions.system(today, page_words)}]
    for asked, answered in earlier or []:
        messages += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
    return [*messages, {"role": "user", "content": question}]


def tool_calls(asked: ToolCalls) -> list[ToolCall]:
    return [ToolCall(call.id, call.name, _arguments(call.arguments)) for call in asked.calls]


def _arguments(text: str) -> dict | None:
    if not text.strip():
        return {}
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def assistant_message(words: str, calls: list[ToolCall]) -> dict:
    """The model's own turn, written back so the next round knows which tools it asked for."""
    return {
        "role": "assistant",
        "content": words,
        "tool_calls": [
            {"id": call.id, "type": "function", "function": {"name": call.name, "arguments": json.dumps(call.arguments)}}
            for call in calls
        ],
    }


def tool_message(call: ToolCall, result: dict) -> dict:
    return {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)}
