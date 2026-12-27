import json

from moneythread.platform.chat_stream import RawCall, StreamPieces, ToolCalls, Words


def line(delta: dict | None = None, finish_reason: str | None = None) -> str:
    """One streamed line as gpt-oss-120b sends it (Coin's spike, 12-12), cut to the fields we read."""
    chunk = {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta or {}, "finish_reason": finish_reason}]}
    return f"data: {json.dumps(chunk)}\n\n"


def read(*chunks: str) -> list:
    reader = StreamPieces()
    return [piece for chunk in chunks for piece in reader.feed(chunk)]


def test_when_the_answer_streams_then_its_words_come_out_in_order():
    assert read(line({"content": "You spent "}), line({"content": "$214.60."}), "data: [DONE]\n\n") == [
        Words("You spent "),
        Words("$214.60."),
    ]


def test_when_the_model_thinks_out_loud_then_its_reasoning_is_dropped():
    assert read(line({"reasoning": "We need", "reasoning_content": "We need"}), line({"content": "Hi."})) == [Words("Hi.")]


def test_when_a_chunk_ends_mid_line_then_the_line_waits_for_the_rest():
    whole = line({"content": "December"})

    assert read(whole[:25], whole[25:]) == [Words("December")]


def test_when_a_tool_call_streams_in_fragments_then_it_comes_out_whole_once_the_model_asks_for_tools():
    assert read(
        line({"tool_calls": [{"index": 0, "id": "call-1", "type": "function", "function": {"name": "category_totals", "arguments": ""}}]}),
        line({"tool_calls": [{"index": 0, "function": {"arguments": '{"month": '}}]}),
        line({"tool_calls": [{"index": 0, "function": {"arguments": '"2026-11"}'}}]}),
        line(finish_reason="tool_calls"),
    ) == [ToolCalls([RawCall(id="call-1", name="category_totals", arguments='{"month": "2026-11"}')])]


def test_when_two_tools_are_asked_for_then_both_come_out_in_their_order():
    assert read(
        line({"tool_calls": [{"index": 0, "id": "call-1", "function": {"name": "budget", "arguments": '{"month": "2026-12"}'}}]}),
        line({"tool_calls": [{"index": 1, "id": "call-2", "function": {"name": "recurring_bills", "arguments": "{}"}}]}),
        line(finish_reason="tool_calls"),
    ) == [
        ToolCalls(
            [
                RawCall(id="call-1", name="budget", arguments='{"month": "2026-12"}'),
                RawCall(id="call-2", name="recurring_bills", arguments="{}"),
            ]
        )
    ]


def test_when_a_line_is_not_data_then_it_is_skipped():
    assert read(": keep-alive\n\n", "\n", line({"content": "Hi."})) == [Words("Hi.")]


def test_when_the_stream_ends_with_a_tool_call_but_no_finish_then_the_end_hands_it_out():
    reader = StreamPieces()
    reader.feed(line({"tool_calls": [{"index": 0, "id": "call-1", "function": {"name": "recurring_bills", "arguments": "{}"}}]}))

    assert reader.end() == [ToolCalls([RawCall(id="call-1", name="recurring_bills", arguments="{}")])]
    assert reader.end() == []


def test_when_pieces_report_their_cost_then_the_neurons_add_up():
    reader = StreamPieces()
    for neurons in (5.5, 0.25, 0.25):
        chunk = {"choices": [{"index": 0, "delta": {"content": "a"}}], "usage": {"neurons": neurons}}
        reader.feed(f"data: {json.dumps(chunk)}\n\n")

    assert reader.neurons == 6.0
