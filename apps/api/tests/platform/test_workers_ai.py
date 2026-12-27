import json
from types import SimpleNamespace

import anyio
import pytest

from moneythread.platform.chat_stream import RawCall, ToolCalls, Words
from moneythread.platform.workers_ai import EMBEDDING_MODEL, ModelUnavailable, WorkersAi, reply_text

pytestmark = pytest.mark.anyio


class FakeAiBinding:
    """Stands in for env.AI: answers `run` with a queued reply, or raises, and records what it was sent."""

    def __init__(self, reply=None, error: Exception | None = None):
        self.reply = reply
        self.error = error
        self.runs: list[tuple] = []

    async def run(self, model: str, body: dict, *options: dict):
        self.runs.append((model, body, *options))
        if self.error is not None:
            raise self.error
        return self.reply


async def test_when_a_gateway_is_named_then_each_call_goes_through_it_with_its_logs_off():
    binding = FakeAiBinding(reply={"data": [[0.1]]})

    await WorkersAi(binding, gateway="moneythread-local").embed(["title: UBER *TRIP | text: Uber"])

    [(_, _, options)] = binding.runs
    assert options == {"gateway": {"id": "moneythread-local", "collectLog": False}}


async def test_when_no_gateway_is_named_then_calls_go_straight_to_workers_ai():
    binding = FakeAiBinding(reply={"data": [[0.1]]})

    await WorkersAi(binding).embed(["title: UBER *TRIP | text: Uber"])

    [run] = binding.runs
    assert len(run) == 2


async def test_when_texts_are_embedded_then_embeddinggemma_gets_them_and_each_comes_back_as_its_numbers_in_order():
    binding = FakeAiBinding(reply={"data": [[0.1, 0.2], [0.3, 0.4]]})

    vectors = await WorkersAi(binding).embed(["title: UBER *TRIP | text: Uber", "title: LYFT | text: Lyft"])

    assert binding.runs == [
        ("@cf/google/embeddinggemma-2", {"input": ["title: UBER *TRIP | text: Uber", "title: LYFT | text: Lyft"]})
    ]
    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    assert EMBEDDING_MODEL == "@cf/google/embeddinggemma-2"


async def test_when_the_model_wraps_each_vector_in_an_embedding_field_then_the_numbers_are_read_from_it():
    binding = FakeAiBinding(reply={"data": [{"embedding": [0.5, 0.6]}]})

    assert await WorkersAi(binding).embed(["title: NETFLIX.COM | text: Netflix"]) == [[0.5, 0.6]]


async def test_when_there_is_nothing_to_embed_then_the_model_is_not_called():
    binding = FakeAiBinding()

    assert await WorkersAi(binding).embed([]) == []
    assert binding.runs == []


async def test_when_a_chat_model_is_asked_then_it_gets_the_messages_and_options_and_its_reply_comes_back():
    reply = {"choices": [{"message": {"role": "assistant", "content": "[1]"}}]}
    binding = FakeAiBinding(reply=reply)
    messages = [{"role": "user", "content": "Search: rides"}]

    answer = await WorkersAi(binding).chat("@cf/openai/gpt-oss-120b", messages, max_tokens=4000, reasoning_effort="low")

    assert binding.runs == [
        ("@cf/openai/gpt-oss-120b", {"messages": messages, "max_tokens": 4000, "reasoning": {"effort": "low"}})
    ]
    assert reply_text(answer) == "[1]"


def test_when_a_reply_has_no_choices_but_a_response_then_that_is_its_text():
    assert reply_text({"response": "[2]"}) == "[2]"
    assert reply_text({"choices": [{"message": {"content": None}}]}) is None


async def test_when_a_chat_model_takes_longer_than_the_limit_then_the_caller_gets_model_unavailable():
    class SlowBinding(FakeAiBinding):
        async def run(self, model, body, *options):
            await anyio.sleep(1)

    with pytest.raises(ModelUnavailable):
        await WorkersAi(SlowBinding()).chat("@cf/openai/gpt-oss-120b", [], max_tokens=10, timeout_seconds=0.01)


async def test_when_workers_ai_fails_then_the_caller_gets_model_unavailable():
    binding = FakeAiBinding(error=RuntimeError("AiError: 3040: Capacity temporarily exceeded"))

    with pytest.raises(ModelUnavailable):
        await WorkersAi(binding).embed(["title: SHELL OIL | text: Shell"])


def logged_calls(capsys) -> list[dict]:
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    return [line for line in lines if line["event"] == "ai_call"]


async def test_when_a_chat_model_answers_then_one_ai_call_line_says_the_model_tokens_and_time_but_no_words(capsys):
    reply = {
        "choices": [{"message": {"content": "[1, 3]"}}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 120, "total_tokens": 1020},
    }
    messages = [{"role": "user", "content": "Search: birthday dinner\n1. UBER *TRIP; note: birthday meal at Kofi's"}]

    await WorkersAi(FakeAiBinding(reply=reply)).chat("@cf/openai/gpt-oss-120b", messages, max_tokens=4000)

    [line] = logged_calls(capsys)
    assert line["model"] == "@cf/openai/gpt-oss-120b"
    assert line["outcome"] == "ok"
    assert (line["tokens_in"], line["tokens_out"]) == (900, 120)
    assert isinstance(line["seconds"], float)
    assert "Kofi" not in json.dumps(line) and "[1, 3]" not in json.dumps(line)


async def test_when_texts_are_embedded_then_the_ai_call_line_counts_them_and_leaves_tokens_empty_if_none_came(capsys):
    await WorkersAi(FakeAiBinding(reply={"data": [[0.1], [0.2]]})).embed(["title: A | text: none", "title: B | text: none"])

    [line] = logged_calls(capsys)
    assert (line["model"], line["outcome"], line["texts"]) == (EMBEDDING_MODEL, "ok", 2)
    assert (line["tokens_in"], line["tokens_out"]) == (None, None)


async def test_when_the_model_fails_or_is_too_slow_then_its_ai_call_line_says_which(capsys):
    class SlowBinding(FakeAiBinding):
        async def run(self, model, body, *options):
            await anyio.sleep(1)

    failing = WorkersAi(FakeAiBinding(error=RuntimeError("AiError: 3040: Capacity temporarily exceeded")))
    with pytest.raises(ModelUnavailable):
        await failing.chat("@cf/openai/gpt-oss-120b", [], max_tokens=10)
    with pytest.raises(ModelUnavailable):
        await WorkersAi(SlowBinding()).chat("@cf/openai/gpt-oss-120b", [], max_tokens=10, timeout_seconds=0.01)

    failed, slow = logged_calls(capsys)
    assert (failed["outcome"], failed["reason"]) == ("failed", "RuntimeError")
    assert (slow["outcome"], slow["reason"]) == ("timed_out", "TimeoutError")


class FakeReadableStream:
    """Stands in for the JS ReadableStream the binding returns for stream: true; each read hands out one chunk."""

    def __init__(self, chunks: list[bytes], stall: bool = False):
        self.chunks = list(chunks)
        self.stall = stall

    def getReader(self):  # noqa: N802 (the JS name)
        return self

    async def read(self):
        if self.stall:
            await anyio.sleep(1)
        if not self.chunks:
            return SimpleNamespace(done=True, value=None)
        return SimpleNamespace(done=False, value=self.chunks.pop(0))


def streamed(*deltas: dict, finish_reason: str | None = None) -> bytes:
    lines = [{"choices": [{"index": 0, "delta": delta, "finish_reason": None}], "usage": {"neurons": 1.0}} for delta in deltas]
    if finish_reason:
        lines.append({"choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}]})
    return "".join(f"data: {json.dumps(line, ensure_ascii=False)}\n\n" for line in lines).encode() + b"data: [DONE]\n\n"


TOOLS = [{"type": "function", "function": {"name": "category_totals", "parameters": {"type": "object", "properties": {}}}}]


async def test_when_a_chat_streams_then_it_asks_for_a_stream_with_the_tools_and_hands_out_the_words():
    binding = FakeAiBinding(reply=FakeReadableStream([streamed({"content": "You spent "}, {"content": "$214.60."})]))
    messages = [{"role": "user", "content": "Eating out in November?"}]

    pieces = [p async for p in WorkersAi(binding).chat_stream("@cf/openai/gpt-oss-120b", messages, tools=TOOLS, max_tokens=4000)]

    assert binding.runs == [
        (
            "@cf/openai/gpt-oss-120b",
            {"messages": messages, "tools": TOOLS, "max_tokens": 4000, "stream": True, "reasoning": {"effort": "low"}},
        )
    ]
    assert pieces == [Words("You spent "), Words("$214.60.")]


async def test_when_a_streamed_tool_call_and_a_letter_are_cut_across_chunks_then_both_come_out_whole():
    whole = streamed({"content": "Café "}) + streamed(
        {"tool_calls": [{"index": 0, "id": "call-1", "function": {"name": "category_totals", "arguments": '{"month": "2026-11"}'}}]},
        finish_reason="tool_calls",
    )
    cut = whole.index("é".encode()) + 1
    binding = FakeAiBinding(reply=FakeReadableStream([whole[:cut], whole[cut:]]))

    pieces = [p async for p in WorkersAi(binding).chat_stream("@cf/openai/gpt-oss-120b", [], tools=TOOLS, max_tokens=4000)]

    assert pieces == [Words("Café "), ToolCalls([RawCall("call-1", "category_totals", '{"month": "2026-11"}')])]


async def test_when_the_stream_stalls_or_breaks_then_the_caller_gets_model_unavailable_and_one_line_says_so(capsys):
    stalled = WorkersAi(FakeAiBinding(reply=FakeReadableStream([], stall=True)))
    broken = WorkersAi(FakeAiBinding(reply=FakeReadableStream([b"data: {not json\n\n"])))

    with pytest.raises(ModelUnavailable):
        [p async for p in stalled.chat_stream("@cf/openai/gpt-oss-120b", [], tools=TOOLS, max_tokens=10, timeout_seconds=0.01)]
    with pytest.raises(ModelUnavailable):
        [p async for p in broken.chat_stream("@cf/openai/gpt-oss-120b", [], tools=TOOLS, max_tokens=10)]

    slow, failed = logged_calls(capsys)
    assert (slow["outcome"], failed["outcome"]) == ("timed_out", "failed")


async def test_when_the_model_never_even_starts_a_stream_then_the_caller_gets_model_unavailable():
    class SilentBinding:
        async def run(self, model, body, *options):
            await anyio.sleep(1)

    with pytest.raises(ModelUnavailable):
        [p async for p in WorkersAi(SilentBinding()).chat_stream("@cf/openai/gpt-oss-120b", [], tools=TOOLS, max_tokens=10, timeout_seconds=0.01)]


async def test_when_a_stream_finishes_then_one_ai_call_line_says_its_neurons_but_no_words(capsys):
    binding = FakeAiBinding(reply=FakeReadableStream([streamed({"content": "Kofi's dinner"}, {"content": " was $40."})]))

    [p async for p in WorkersAi(binding).chat_stream("@cf/openai/gpt-oss-120b", [], tools=TOOLS, max_tokens=4000)]

    [line] = logged_calls(capsys)
    assert (line["outcome"], line["streamed"], line["neurons"]) == ("ok", True, 2.0)
    assert "Kofi" not in json.dumps(line)
