from collections.abc import AsyncIterator
from typing import Protocol

from moneythread.platform.chat_stream import ToolCalls, Words


class Chat(Protocol):
    """platform.workers_ai.WorkersAi, or a fake in tests."""

    def chat_stream(
        self, model: str, messages: list[dict], *, tools: list[dict], max_tokens: int, reasoning_effort: str
    ) -> AsyncIterator[Words | ToolCalls]: ...
