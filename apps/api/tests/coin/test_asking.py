import datetime as dt
import json
from uuid import uuid4

import pytest

from tests.ai_fakes import FakeModel
from moneythread.coin.asking import CANT_ANSWER_EXAMPLES, FOOTNOTE, MAX_ROUNDS, UNCLEAR, ask
from moneythread.coin.models import Answer, Done, Step, Text, ToolUse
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
    earlier = [("How much on Eating out?", "You spent **$186.10** on Eating out in December.")]

    [*events, done] = await events_of(model, "And in November?", page=DECEMBER_PAGE, page_words="Transactions, December 2026", earlier=earlier)

    assert model.streamed[0]["messages"][1:] == [
        {"role": "user", "content": "How much on Eating out?"},
        {"role": "assistant", "content": "You spent **$186.10** on Eating out in December."},
        {"role": "user", "content": "And in November?"},
    ]
    assert Step("Categories", NOVEMBER) in events
    assert isinstance(done, Done) and (done.answer.used, done.answer.from_page) == ([ToolUse("Categories", NOVEMBER)], [])


async def test_when_no_tool_fits_then_the_answer_is_cant_answer_with_questions_coin_can_answer():
    model = FakeModel(streams=[[Words("I can only answer questions about your money.")]])

    [*_, done] = await events_of(model, "What's the weather in Accra?")

    assert done == Done(Answer("I can only answer questions about your money.", [], "cant_answer", examples=CANT_ANSWER_EXAMPLES))
    assert len(CANT_ANSWER_EXAMPLES) == 2


async def test_when_the_model_names_a_tool_not_on_the_menu_then_it_is_told_so_nothing_runs_and_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("delete_everything", "{}"))], [Words("I can't do that.")]])

    *events, done = await events_of(model)

    assert not any(isinstance(event, Step) for event in events)
    assert "not a tool" in json.loads(model.streamed[1]["messages"][-1]["content"])["error"]
    assert done == Done(Answer(UNCLEAR, [], "unclear", examples=CANT_ANSWER_EXAMPLES))


async def test_when_the_inputs_were_cut_off_and_the_model_gives_up_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-'))], [Words("Sorry, something went wrong.")]])

    [*_, done] = await events_of(model)

    assert done == Done(Answer(UNCLEAR, [], "unclear", examples=CANT_ANSWER_EXAMPLES))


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


async def test_when_three_pages_are_read_one_after_another_then_there_is_still_a_turn_to_answer():
    reads: list[Words | ToolCalls | Exception] = [asks(("category_totals", '{"month": "2026-11"}'))]
    model = FakeModel(streams=[reads, reads, reads, [Words("You can afford it.")]])

    [*_, done] = await events_of(model, "Should I buy a car?")

    assert isinstance(done, Done) and (done.answer.text, done.answer.outcome) == ("You can afford it.", "answered")


async def test_when_the_model_still_asks_for_tools_after_the_last_round_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))]])

    [*_, done] = await events_of(model)

    assert len(model.streamed) == MAX_ROUNDS
    assert isinstance(done, Done) and done.answer.outcome == "unclear"
    assert done.answer.examples == CANT_ANSWER_EXAMPLES


async def test_when_the_model_writes_nothing_then_the_answer_is_unclear():
    model = FakeModel(streams=[[asks(("category_totals", '{"month": "2026-11"}'))], [Words("  ")]])

    [*_, done] = await events_of(model)

    assert isinstance(done, Done) and done.answer.outcome == "unclear"
    assert done.answer.text


async def test_when_the_model_is_down_then_asking_fails_before_anything_is_said():
    with pytest.raises(ModelUnavailable):
        await events_of(FakeModel(down=True))
