import datetime as dt
import json
import re

import pytest

from moneythread.coin.conversation import ToolCall, assistant_message, opening, tool_calls, tool_message
from moneythread.coin.models import Earlier
from moneythread.platform.chat_stream import RawCall, ToolCalls

TODAY = dt.date(2026, 12, 12)


def test_when_a_question_opens_then_coin_is_told_the_date_and_to_take_every_number_from_a_tool():
    system, user = opening("How much did I spend on Eating out in November?", TODAY)

    assert system["role"] == "system"
    assert "Saturday, December 12, 2026" in system["content"]
    assert "Use the tools for every number" in system["content"]
    assert user == {"role": "user", "content": "How much did I spend on Eating out in November?"}


def test_when_a_question_opens_then_coin_is_held_to_the_numbers_it_was_given():
    system, _ = opening("How much came in this month?", TODAY)

    assert "digit for digit" in system["content"]
    assert "never say you changed, saved or will remember something" in system["content"]


def test_when_the_examples_show_coin_how_to_talk_then_they_hold_no_amount_it_could_repeat():
    """The model copies what it is shown; an amount in an example could turn up in an answer."""
    system, _ = opening("How much came in this month?", TODAY)

    assert "Him: " in system["content"] and "$A" in system["content"]
    assert re.search(r"\$\s*\d", system["content"]) is None


def test_when_a_question_names_no_month_then_coin_is_told_the_talks_month_comes_before_the_pages():
    system, _ = opening("What about Groceries?", TODAY, page_words="Transactions, December 2026")

    assert "the month the two of you are already talking about, then the month on his page, then this month" in system["content"]


def test_when_the_page_is_described_then_coin_is_told_to_use_it_only_for_what_the_question_leaves_out():
    system, _ = opening("How much on Eating out?", TODAY, page_words="Transactions, December 2026")

    assert "He is looking at Transactions, December 2026." in system["content"]
    assert "a category or month he names wins" in system["content"]


def test_when_the_page_is_described_then_these_means_the_rows_on_it_not_a_new_search():
    system, _ = opening("How much are these?", TODAY, page_words='Transactions, December 2026, searching "uber"')

    assert '"These" means the rows on his page: read them with page_rows, which keeps every filter' in system["content"]


def test_when_a_question_opens_then_this_month_is_written_the_way_the_tools_take_it():
    system, _ = opening("Where am I bleeding money the most?", TODAY)

    assert "This month is 2026-12" in system["content"]


def test_when_a_page_shows_a_month_then_coin_is_told_that_month_is_the_one_he_means():
    system, _ = opening("How much on Eating out?", TODAY, page_words="Budget, November 2026")

    assert "He names no month: use the one on his page, not this month" in system["content"]


def test_when_no_page_is_described_then_nothing_is_said_about_one():
    system, _ = opening("How much on Eating out?", TODAY)

    assert "He is looking at" not in system["content"]


def test_when_earlier_turns_are_given_then_they_come_between_the_instructions_and_the_question():
    messages = opening("And in November?", TODAY, earlier=[Earlier("Eating out in December?", "You spent $186.10.")])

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
