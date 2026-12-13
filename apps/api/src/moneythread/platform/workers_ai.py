import asyncio
import time
from typing import Any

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

    async def _run(self, model: str, body: dict, timeout_seconds: float, **fields: Any) -> Any:
        """Each call leaves one `ai_call` line: what it cost and how it went, never the words sent or received."""
        options = [{"gateway": {"id": self.gateway, "collectLog": False}}] if self.gateway else []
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


def _since(started: float) -> float:
    return round(time.monotonic() - started, 3)


def reply_text(reply: dict) -> str | None:
    """What a chat model said: the first choice's message, or `response` from models that answer that way."""
    choices = reply.get("choices") or []
    if choices:
        return choices[0].get("message", {}).get("content")
    return reply.get("response")
