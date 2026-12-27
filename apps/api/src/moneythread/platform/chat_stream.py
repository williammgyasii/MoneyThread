"""A chat model's streamed reply, read as it arrives: the words to show, and the tools it asks for, whole.

The lines are the OpenAI shape Workers AI streams: `data: {chat.completion.chunk}`, then `data: [DONE]`. A tool
call comes in pieces: the first holds its id and name, the rest add to its arguments."""

import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Words:
    text: str


@dataclass(frozen=True)
class RawCall:
    """A tool the model asked for, its arguments still the text it wrote: reading them is the caller's job."""

    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ToolCalls:
    calls: list[RawCall]


@dataclass
class _Building:
    id: str = ""
    name: str = ""
    arguments: str = ""


@dataclass
class StreamPieces:
    """Fed the reply chunk by chunk; a chunk can end anywhere, even mid-line."""

    neurons: float = 0.0
    _rest: str = ""
    _calls: dict[int, _Building] = field(default_factory=dict)

    def feed(self, chunk: str) -> list[Words | ToolCalls]:
        *lines, self._rest = (self._rest + chunk).split("\n")
        pieces: list[Words | ToolCalls] = []
        for line in lines:
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if data and data != "[DONE]":
                pieces.extend(self._read(json.loads(data)))
        return pieces

    def end(self) -> list[Words | ToolCalls]:
        """Tool calls still being built when the stream stops: some models end without saying they want tools."""
        return self._called()

    def _read(self, chunk: dict) -> list[Words | ToolCalls]:
        self.neurons += (chunk.get("usage") or {}).get("neurons") or 0.0
        pieces: list[Words | ToolCalls] = []
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("content"):
                pieces.append(Words(delta["content"]))
            for fragment in delta.get("tool_calls") or []:
                building = self._calls.setdefault(fragment.get("index", 0), _Building())
                function = fragment.get("function") or {}
                building.id = fragment.get("id") or building.id
                building.name = function.get("name") or building.name
                building.arguments += function.get("arguments") or ""
            if choice.get("finish_reason") == "tool_calls":
                pieces.extend(self._called())
        return pieces

    def _called(self) -> list[Words | ToolCalls]:
        if not self._calls:
            return []
        calls = [RawCall(b.id, b.name, b.arguments) for _, b in sorted(self._calls.items())]
        self._calls = {}
        return [ToolCalls(calls)]
