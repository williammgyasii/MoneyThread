import asyncio
import codecs
from collections.abc import AsyncIterator
import time
from typing import Any

from moneythread.platform.chat_stream import StreamPieces, ToolCalls, Words
from moneythread.platform.logs import log

# The index was made for this model's 768 numbers: a new model needs a new index.
EMBEDDING_MODEL = "@cf/google/embeddinggemma-2"
TIMEOUT_SECONDS = 20


class ModelUnavailable(Exception):
    """Workers AI answered with an error, or not within the time limit."""


class WorkersAi:
    """The one reach to the Workers AI binding (env.AI)."""

    def __init__(self, binding: Any, gateway: str | None = None):
        self._binding = binding
        # An AI Gateway's name: its rate limit and dashboard, with its prompt logs off.
        self.gateway = gateway

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, in order. The texts carry the model's own labels (meaning.wording)."""
        if not texts:
            return []
        reply = await self._run(EMBEDDING_MODEL, {"input": texts}, TIMEOUT_SECONDS, texts=len(texts))
        return [list(item["embedding"]) if isinstance(item, dict) else list(item) for item in reply["data"]]

    async def chat(
        self,
        model: str,
        messages: list[dict],
        *,
        max_tokens: int,
        reasoning_effort: str | None = None,
        timeout_seconds: float = TIMEOUT_SECONDS,
    ) -> dict:
        """The model's reply in the OpenAI shape (`choices[0].message`). A reasoning model spends `max_tokens` on its
        thinking too, so a short limit can leave no answer."""
        body: dict[str, Any] = {"messages": messages, "max_tokens": max_tokens}
        if reasoning_effort is not None:
            body["reasoning"] = {"effort": reasoning_effort}
        return await self._run(model, body, timeout_seconds)

    async def chat_stream(
        self,
        model: str,
        messages: list[dict],
        *,
        tools: list[dict],
        max_tokens: int,
        reasoning_effort: str = "low",
        timeout_seconds: float = TIMEOUT_SECONDS,
    ) -> AsyncIterator[Words | ToolCalls]:
        """The reply as it is written: its words, and each round's tool calls whole. `timeout_seconds` is the
        longest wait for the next piece, so a model that stops halfway is let go too."""
        body = {"messages": messages, "tools": tools, "max_tokens": max_tokens, "stream": True, "reasoning": {"effort": reasoning_effort}}
        started = time.monotonic()
        pieces = StreamPieces()
        decoder = codecs.getincrementaldecoder("utf-8")()
        try:
            stream = await asyncio.wait_for(self._binding.run(model, body, *self._options()), timeout_seconds)
            reader = stream.getReader()
            while True:
                chunk = await asyncio.wait_for(reader.read(), timeout_seconds)
                if chunk.done:
                    break
                for piece in pieces.feed(decoder.decode(_bytes(chunk.value))):
                    yield piece
            for piece in pieces.end():
                yield piece
        except Exception as error:
            outcome = "timed_out" if isinstance(error, TimeoutError) else "failed"
            log("ai_call", level="warning", model=model, outcome=outcome, reason=type(error).__name__, streamed=True, seconds=_since(started))
            raise ModelUnavailable(f"{model}: {type(error).__name__}") from error
        log("ai_call", model=model, outcome="ok", streamed=True, neurons=round(pieces.neurons, 3), seconds=_since(started))

    def _options(self) -> list[dict]:
        return [{"gateway": {"id": self.gateway, "collectLog": False}}] if self.gateway else []

    async def _run(self, model: str, body: dict, timeout_seconds: float, **fields: Any) -> Any:
        """Each call leaves one `ai_call` line: what it cost and how it went, never the words sent or received."""
        options = self._options()
        started = time.monotonic()
        try:
            reply = await asyncio.wait_for(self._binding.run(model, body, *options), timeout_seconds)
        except Exception as error:
            outcome = "timed_out" if isinstance(error, TimeoutError) else "failed"
            log("ai_call", level="warning", model=model, outcome=outcome, reason=type(error).__name__, seconds=_since(started), **fields)
            raise ModelUnavailable(f"{model}: {type(error).__name__}") from error
        usage = (reply.get("usage") or {}) if isinstance(reply, dict) else {}
        log(
            "ai_call",
            model=model,
            outcome="ok",
            tokens_in=usage.get("prompt_tokens"),
            tokens_out=usage.get("completion_tokens"),
            seconds=_since(started),
            **fields,
        )
        return reply


def _bytes(value: Any) -> bytes:
    """A piece of the stream: a JS Uint8Array on the Worker, bytes in tests."""
    return value.to_bytes() if hasattr(value, "to_bytes") else bytes(value)


def _since(started: float) -> float:
    return round(time.monotonic() - started, 3)


def reply_text(reply: dict) -> str | None:
    """What a chat model said: the first choice's message, or `response` from models that answer that way."""
    choices = reply.get("choices") or []
    if choices:
        return choices[0].get("message", {}).get("content")
    return reply.get("response")
