import datetime as dt
import json

import pytest

from moneythread.coin.conversation import ToolCall, assistant_message, opening, tool_calls, tool_message
from moneythread.platform.chat_stream import RawCall, ToolCalls

TODAY = dt.date(2026, 12, 12)


def test_when_a_question_opens_then_coin_is_told_the_date_and_to_take_every_number_from_a_tool():
    system, user = opening("How much did I spend on Eating out in November?", TODAY)

    assert system["role"] == "system"
    assert "Saturday, December 12, 2026" in system["content"]
    assert "Use the tools for every number" in system["content"]
    assert user == {"role": "user", "content": "How much did I spend on Eating out in November?"}


def test_when_a_question_opens_then_coin_answers_first_then_breaks_it_down_with_only_bold_and_dash_lists():
    system, _ = opening("How much came in this month?", TODAY)

    assert "Start with the answer in one sentence, with its total in **bold** when there is one" in system["content"]
    assert "the biggest first, or the soonest first when the lines have dates" in system["content"]
    assert 'a short list of up to six lines, each starting with "- "' in system["content"]
    assert "Use a total a tool gives; never add lines up yourself" in system["content"]
    assert "No headings, tables, links or other Markdown" in system["content"]
    assert "Every dollar amount you write must be in a tool's result, digit for digit" in system["content"]
    assert "End with at most one sentence on what stands out, in words only, with no amounts" in system["content"]
    assert "one to three" not in system["content"]
    assert "whether the reader can afford it and how they are doing are questions about their money" in system["content"]


def test_when_the_page_is_described_then_coin_is_told_to_use_it_only_for_what_the_question_leaves_out():
    system, _ = opening("How much on Eating out?", TODAY, page_words="Transactions, December 2026")

    assert "The reader is looking at Transactions, December 2026." in system["content"]
    assert "a month or category named in the question wins" in system["content"]


def test_when_the_page_is_described_then_these_means_the_rows_on_it_not_a_new_search():
    system, _ = opening("How much are these?", TODAY, page_words='Transactions, December 2026, searching "uber"')

    assert '"These" means the rows on his page: read them with page_rows, which keeps every filter' in system["content"]


def test_when_no_page_is_described_then_nothing_is_said_about_one():
    system, _ = opening("How much on Eating out?", TODAY)

    assert "looking at" not in system["content"]


def test_when_earlier_turns_are_given_then_they_come_between_the_instructions_and_the_question():
    messages = opening("And in November?", TODAY, earlier=[("Eating out in December?", "You spent $186.10.")])

    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[1:3] == [
        {"role": "user", "content": "Eating out in December?"},
        {"role": "assistant", "content": "You spent $186.10."},
    ]


def test_when_the_model_asks_for_tools_then_each_call_has_its_inputs_read():
    calls = tool_calls(ToolCalls([RawCall("call-1", "category_totals", '{"month": "2026-11"}'), RawCall("call-2", "recurring_bills", "")]))

    assert calls == [ToolCall("call-1", "category_totals", {"month": "2026-11"}), ToolCall("call-2", "recurring_bills", {})]


@pytest.mark.parametrize("arguments", ['{"month": "2026-', "[1, 2]", "null"])
def test_when_a_calls_inputs_are_not_a_whole_object_then_they_read_as_none(arguments):
    [call] = tool_calls(ToolCalls([RawCall("call-1", "category_totals", arguments)]))

    assert call.arguments is None


def test_when_tools_ran_then_the_model_is_told_what_it_asked_for_and_what_each_returned():
    call = ToolCall("call-1", "category_totals", {"month": "2026-11"})

    assert assistant_message("Let me look.", [call]) == {
        "role": "assistant",
        "content": "Let me look.",
        "tool_calls": [{"id": "call-1", "type": "function", "function": {"name": "category_totals", "arguments": '{"month": "2026-11"}'}}],
    }
    assert tool_message(call, {"month": "2026-11", "categories": []}) == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": '{"month": "2026-11", "categories": []}',
    }


def test_when_a_tools_result_goes_to_the_model_then_its_amounts_are_written_as_the_answer_should_write_them():
    result = {"month": "2026-11", "total": "1234.56", "rows": 9, "lines": [{"name": "Rent", "left": "-1037.36", "due": "2026-12-01"}], "none": None}

    message = tool_message(ToolCall("call-1", "budget", {}), result)

    assert json.loads(message["content"]) == {
        "month": "2026-11", "total": "$1,234.56", "rows": 9, "lines": [{"name": "Rent", "left": "-$1,037.36", "due": "2026-12-01"}], "none": None,
    }
