"""The messages a question becomes, and the tool calls read back out of the model's reply. No model, no database."""

import datetime as dt
import json
import re
from dataclasses import dataclass
from decimal import Decimal

from moneythread.coin import instructions
from moneythread.coin.models import Earlier
from moneythread.platform.chat_stream import ToolCalls

# How the API writes money (platform.money_json): two decimals, no sign but minus.
_MONEY = re.compile(r"^-?\d+\.\d\d$")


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
    earlier: list[Earlier] | None = None,
) -> list[dict]:
    """The instructions, the earlier turns oldest first, then the question."""
    messages = [{"role": "system", "content": instructions.system(today, page_words)}]
    for turn in earlier or []:
        messages += [{"role": "user", "content": turn.question}, {"role": "assistant", "content": turn.answer}]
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
    return {"role": "tool", "tool_call_id": call.id, "content": json.dumps(_written_out(result))}


def _written_out(value):
    """1234.56 as $1,234.56: the model copies amounts as it gets them, so they come the way an answer writes them."""
    if isinstance(value, dict):
        return {key: _written_out(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_written_out(item) for item in value]
    if isinstance(value, str) and _MONEY.match(value):
        amount = Decimal(value)
        return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"
    return value
