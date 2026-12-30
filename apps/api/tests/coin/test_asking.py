import datetime as dt
import json
from uuid import uuid4

import pytest

from tests.ai_fakes import FakeModel
from moneythread.coin.asking import EXAMPLES, FOOTNOTE, MAX_ROUNDS, UNCLEAR, ask
from moneythread.coin.models import Answer, Done, Earlier, Step, Text, ToolUse
from moneythread.coin.page import Page
from moneythread.coin.tools.tool import BadInput, Tool, ToolContext, month_of
from moneythread.platform.chat_stream import RawCall, ToolCalls, Words
from moneythread.platform.models import User
from moneythread.platform.workers_ai import ModelUnavailable

pytestmark = pytest.mark.anyio

TODAY = dt.date(2026, 12, 12)
NOVEMBER = dt.date(2026, 11, 1)
DECEMBER_PAGE = Page("/transactions", "Transactions", months=(dt.date(2026, 12, 1),))
CONTEXT = ToolContext(database=object(), user=User(id=uuid4(), email="reader@example.com"), today=TODAY)  # type: ignore[arg-type]


async def eating_out(context: ToolContext, arguments: dict) -> dict:
    return {"month": f"{month_of(arguments):%Y-%m}", "spent": [{"category": "Eating out", "amount": "214.60", "rows": 9}]}


TOTALS = Tool(name="category_totals", description="Each category's total for one month.", page="Categories", run=eating_out, inputs={"month": {"type": "string"}}, required=("month",))


def asks(*calls: tuple[str, str]) -> ToolCalls:
    return ToolCalls([RawCall(f"call-{n}", name, arguments) for n, (name, arguments) in enumerate(calls, 1)])


async def events_of(model: FakeModel, question: str = "How much did I spend on Eating out in November?", **options):
    return [event async for event in ask(CONTEXT, model, "coin-model", question, tools=(TOTALS,), **options)]


async def test_when_the_model_reads_a_tool_then_answers_then_the_step_and_the_words_stream_and_the_answer_names_the_page():
    model = FakeModel(streams=[
        [Words("Let me look."), asks(("category_totals", '{"month": "2026-11"}'))],
        [Words("You spent "), Words("$214.60 on Eating out.")],
    ])

    events = await events_of(model)

    assert events == [
        Text("Let me look."),
        Step("Categories", NOVEMBER),
        Text("You spent "),
        Text("$214.60 on Eating out."),
        Done(Answer("You spent $214.60 on Eating out.", [ToolUse("Categories", NOVEMBER)], "answered", note=FOOTNOTE)),
    ]


async def test_when_the_tool_ran_then_the_next_round_hears_what_the_model_asked_for_and_what_came_back():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("You spent $214.60.")]])

    await events_of(model)

    _, again = model.streamed
    assistant, tool = again["messages"][-2:]
    assert assistant["tool_calls"][0]["function"] == {"name": "category_totals", "arguments": '{"month": "2026-11"}'}
    assert tool["tool_call_id"] == "call-1"
    assert json.loads(tool["content"])["spent"][0]["amount"] == "$214.60"


async def test_each_round_offers_the_menu_with_the_settings_model_and_room_to_think():
    model = FakeModel(streams=[[Words("Hello.")]])

    await events_of(model)

    [call] = model.streamed
    assert call["model"] == "coin-model"
    assert [tool["function"]["name"] for tool in call["tools"]] == ["category_totals"]
    assert call["max_tokens"] >= 2000
    assert call["messages"][-1] == {"role": "user", "content": "How much did I spend on Eating out in November?"}


async def test_every_round_thinks_as_hard_as_the_setting_says():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("You spent **$214.60**.")]])

    await events_of(model, thinking="medium")

    assert [call["reasoning_effort"] for call in model.streamed] == ["medium", "medium"]


async def test_when_the_page_fills_a_gap_then_the_model_is_told_the_page_and_the_answer_says_what_it_took():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-12"}'))], [Words("You spent $186.10.")]])

    [*_, done] = await events_of(model, "How much on Eating out?", page=DECEMBER_PAGE, page_words="Transactions, December 2026")

    assert "Transactions, December 2026" in model.streamed[0]["messages"][0]["content"]
    assert isinstance(done, Done) and done.answer.from_page == ["December 2026"]


async def test_when_the_question_names_a_month_then_it_beats_the_pages_and_nothing_is_taken_from_the_page():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("You spent $214.60.")]])

    [*_, done] = await events_of(model, "How much on Eating out in November?", page=DECEMBER_PAGE, page_words="Transactions, December 2026")

    assert isinstance(done, Done)
    assert (done.answer.used, done.answer.from_page) == ([ToolUse("Categories", NOVEMBER)], [])


async def test_when_he_follows_a_december_answer_with_and_in_november_then_the_model_hears_december_and_november_is_read():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("You spent **$214.60**.")]])
    earlier = [Earlier("How much on Eating out?", "You spent **$186.10** on Eating out in December.")]

    [*events, done] = await events_of(model, "And in November?", page=DECEMBER_PAGE, page_words="Transactions, December 2026", earlier=earlier)

    assert model.streamed[0]["messages"][1:] == [
        {"role": "user", "content": "How much on Eating out?"},
        {"role": "assistant", "content": "You spent **$186.10** on Eating out in December."},
        {"role": "user", "content": "And in November?"},
    ]
    assert Step("Categories", NOVEMBER) in events
    assert isinstance(done, Done) and (done.answer.used, done.answer.from_page) == ([ToolUse("Categories", NOVEMBER)], [])


async def test_when_coin_replies_without_reading_a_page_then_it_is_plain_talk_with_no_examples_and_no_footnote():
    model = FakeModel(streams=[[Words("That makes sense, then.")]])

    [*_, done] = await events_of(model, "That was for my sister")

    assert done == Done(Answer("That makes sense, then.", [], "chat"))


async def test_when_the_model_names_a_tool_not_on_the_menu_then_it_is_told_so_nothing_runs_and_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("delete_everything", "{}"))], [Words("I can't do that.")]])

    *events, done = await events_of(model)

    assert not any(isinstance(event, Step) for event in events)
    assert "not a tool" in json.loads(model.streamed[1]["messages"][-1]["content"])["error"]
    assert done == Done(Answer(UNCLEAR, [], "unclear", examples=EXAMPLES))


async def test_when_the_inputs_were_cut_off_and_the_model_gives_up_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-'))], [Words("Sorry, something went wrong.")]])

    [*_, done] = await events_of(model)

    assert done == Done(Answer(UNCLEAR, [], "unclear", examples=EXAMPLES))


async def test_when_the_models_inputs_are_cut_off_then_it_is_told_and_may_try_again():
    model = FakeModel(streams=[
        [asks(("category_totals", '{"month": "2026-'))],
        [asks(("category_totals", '{"month": "2026-11"}'))],
        [Words("You spent $214.60.")],
    ])

    [*_, done] = await events_of(model)

    assert "JSON object" in json.loads(model.streamed[1]["messages"][-1]["content"])["error"]
    assert isinstance(done, Done) and done.answer.outcome == "answered"


async def test_when_a_tool_finds_the_inputs_bad_then_the_model_is_told_why():
    async def refuses(context, arguments):
        raise BadInput("month must be YYYY-MM")

    model = FakeModel(streams=[[asks(("category_totals", '{"month": "last month"}'))], [Words("Which month?")]])

    events = [event async for event in ask(CONTEXT, model, "coin-model", "Eating out last month?", tools=(Tool("category_totals", "Totals.", "Categories", refuses),))]

    assert events[0] == Step("Categories", None)
    assert json.loads(model.streamed[1]["messages"][-1]["content"]) == {"error": "month must be YYYY-MM"}


async def test_when_five_pages_are_read_one_after_another_then_there_is_still_a_turn_to_answer():
    reads: list[Words | ToolCalls | Exception] = [asks(("category_totals", '{"month": "2026-11"}'))]
    model = FakeModel(streams=[reads] * 5 + [[Words("You can afford it.")]])

    [*_, done] = await events_of(model, "Should I buy a car?")

    assert isinstance(done, Done) and (done.answer.text, done.answer.outcome) == ("You can afford it.", "answered")


async def test_when_the_model_still_asks_for_tools_after_the_last_round_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))]])

    [*_, done] = await events_of(model)

    assert len(model.streamed) == MAX_ROUNDS == 6
    assert isinstance(done, Done) and done.answer.outcome == "unclear"
    assert done.answer.examples == EXAMPLES


async def test_when_the_model_writes_nothing_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("  ")]])

    [*_, done] = await events_of(model)

    assert isinstance(done, Done) and done.answer.outcome == "unclear"
    assert done.answer.text


async def test_when_the_model_is_down_then_asking_fails_before_anything_is_said():
    with pytest.raises(ModelUnavailable):
        await events_of(FakeModel(down=True))


async def unmatched_in(words: str, question: str = "How much on Eating out in November?", **options) -> list[str]:
    """What is flagged when Coin reads November's $214.60 and then writes these words."""
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words(words)]])
    [*_, done] = await events_of(model, question, **options)
    assert isinstance(done, Done)
    assert done.answer.text == words
    return done.answer.unmatched


async def test_when_every_amount_came_from_a_tool_then_nothing_is_flagged():
    assert await unmatched_in("You spent **$214.60** on Eating out.") == []


async def test_when_coin_wrote_an_amount_no_tool_gave_then_it_is_flagged_and_the_answer_is_kept():
    assert await unmatched_in("You spent $214.60, about $53.65 a week.") == ["$53.65"]


async def test_when_the_amount_is_the_one_he_typed_then_it_is_not_flagged():
    assert await unmatched_in("A $900 flight is more than the $214.60 you spent.", "Can I afford a 900 dollar flight?") == []


async def test_when_an_earlier_answers_amount_is_said_again_then_it_is_not_flagged():
    earlier = [Earlier("And in December?", "You spent $186.10.")]

    assert await unmatched_in("$214.60, against $186.10 in December.", earlier=earlier) == []


async def test_when_an_earlier_amount_was_itself_flagged_then_saying_it_again_flags_it_again():
    earlier = [Earlier("Both together?", "$186.10 and $214.60 make $400.70.", ("$400.70",))]

    assert await unmatched_in("As I said, $400.70, with $186.10 in December.", earlier=earlier) == ["$400.70"]


async def test_when_amounts_are_flagged_then_the_log_says_how_many_and_never_which(capsys):
    await unmatched_in("You spent $214.60, about $53.65 a week.")

    [line] = [json.loads(line) for line in capsys.readouterr().out.splitlines() if "coin_unmatched" in line]
    assert line["amounts"] == 1
    assert "53.65" not in json.dumps(line)


async def test_when_nothing_is_flagged_then_nothing_is_logged(capsys):
    await unmatched_in("You spent $214.60.")

    assert "coin_unmatched" not in capsys.readouterr().out
