"""One question, start to finish: the model picks tools, they run on his data, and the answer streams back."""

import datetime as dt
from collections.abc import AsyncIterator
from dataclasses import replace
from decimal import Decimal

from moneythread.coin import amounts
from moneythread.coin.conversation import ToolCall, assistant_message, opening, tool_calls, tool_message
from moneythread.coin.models import Answer, Done, Earlier, Event, Step, Text, ToolUse
from moneythread.coin.page import Page, taken_from_page
from moneythread.coin.ports import Chat
from moneythread.coin.tools.menu import TOOLS
from moneythread.coin.tools.tool import BadInput, Tool, ToolContext, month_of, schema
from moneythread.platform.chat_stream import ToolCalls
from moneythread.platform.logs import log

# Model turns per question: enough to look at a few pages, open a category or two and answer, short enough to bound the
# wait and the cost.
MAX_ROUNDS = 6
# gpt-oss thinks before it writes, and the thinking counts against this; its default of 256 cuts answers off.
MAX_TOKENS = 4000

FOOTNOTE = "From your own pages; not financial advice."
EXAMPLES = [
    "How much did I spend on Eating out in November?",
    "What did I spend the most on this month?",
]
UNCLEAR = "I couldn't work that out. Try rewording it."


async def ask(
    context: ToolContext,
    chat: Chat,
    model: str,
    question: str,
    *,
    page: Page | None = None,
    page_words: str | None = None,
    earlier: list[Earlier] | None = None,
    tools: tuple[Tool, ...] = TOOLS,
    thinking: str = "low",
) -> AsyncIterator[Event]:
    messages = opening(question, context.today, page_words=page_words, earlier=earlier)
    menu = [schema(tool) for tool in tools]
    given = _said_before(question, earlier or [])
    used: list[ToolUse] = []
    went_wrong = False
    for _ in range(MAX_ROUNDS):
        words: list[str] = []
        asked: ToolCalls | None = None
        async for piece in chat.chat_stream(model, messages, tools=menu, max_tokens=MAX_TOKENS, reasoning_effort=thinking):
            if isinstance(piece, ToolCalls):
                asked = piece
            else:
                words.append(piece.text)
                yield Text(piece.text)
        if asked is None:
            yield Done(_checked(_answer("".join(words).strip(), used, taken_from_page(page, question, used), went_wrong), given))
            return
        calls = tool_calls(asked)
        messages.append(assistant_message("".join(words), calls))
        for call in calls:
            tool = next((t for t in tools if t.name == call.name), None)
            month = _month_or_none(call.arguments or {})
            if tool is not None and call.arguments is not None:
                yield Step(tool.page, month)
            result = await _run(context, tool, call)
            if "error" in result:
                went_wrong = True
            elif tool is not None:
                used.append(ToolUse(tool.page, month))
            messages.append(tool_message(call, result))
            given |= amounts.in_text(messages[-1]["content"])
    yield Done(Answer(UNCLEAR, used, "unclear", examples=EXAMPLES))


async def _run(context: ToolContext, tool: Tool | None, call: ToolCall) -> dict:
    if tool is None:
        return {"error": f"{call.name} is not a tool; use one from the list."}
    if call.arguments is None:
        return {"error": "The inputs must be one JSON object."}
    try:
        return await tool.run(context, call.arguments)
    except BadInput as bad:
        return {"error": str(bad)}


def _answer(text: str, used: list[ToolUse], from_page: list[str], went_wrong: bool) -> Answer:
    """Answered when a page's numbers are behind it; a reply that read nothing is plain talk. A tool call that went
    wrong with nothing read after it is unclear: the question may be fine and only the model's try was bad."""
    if not text or (went_wrong and not used):
        return Answer(UNCLEAR, used, "unclear", examples=EXAMPLES)
    if not used:
        return Answer(text, [], "chat")
    return Answer(text, used, "answered", from_page=from_page, note=FOOTNOTE)


def _said_before(question: str, earlier: list[Earlier]) -> set[Decimal]:
    """The amounts Coin has before it reads anything: his own numbers, and earlier answers' except those flagged in
    them, so a made-up amount doesn't become true by being said twice."""
    said = amounts.typed(question)
    for turn in earlier:
        said |= amounts.typed(turn.question) | (amounts.in_text(turn.answer) - amounts.in_text(" ".join(turn.unmatched)))
    return said


def _checked(answer: Answer, given: set[Decimal]) -> Answer:
    unmatched = amounts.unmatched(answer.text, given)
    if unmatched:
        # How often it happens, never the amounts: they're about his money.
        log("coin_unmatched", level="warning", amounts=len(unmatched))
    return replace(answer, unmatched=unmatched)


def _month_or_none(arguments: dict) -> dt.date | None:
    try:
        return month_of(arguments)
    except BadInput:
        return None
