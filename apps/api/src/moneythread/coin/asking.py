"""One question, start to finish: the model picks tools, they run on his data, and the answer streams back."""

import datetime as dt
from collections.abc import AsyncIterator

from moneythread.coin.conversation import ToolCall, assistant_message, opening, tool_calls, tool_message
from moneythread.coin.models import Answer, Done, Event, Outcome, Step, Text, ToolUse
from moneythread.coin.page import Page, taken_from_page
from moneythread.coin.ports import Chat
from moneythread.coin.tools.menu import TOOLS
from moneythread.coin.tools.tool import BadInput, Tool, ToolContext, month_of, schema
from moneythread.platform.chat_stream import ToolCalls

# Model turns per question: enough to read three pages and answer, short enough to bound the wait and the cost.
MAX_ROUNDS = 4
# gpt-oss thinks before it writes, and the thinking counts against this; its default of 256 cuts answers off.
MAX_TOKENS = 4000

FOOTNOTE = "From your own pages; not financial advice."
CANT_ANSWER_EXAMPLES = [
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
    earlier: list[tuple[str, str]] | None = None,
    tools: tuple[Tool, ...] = TOOLS,
) -> AsyncIterator[Event]:
    messages = opening(question, context.today, page_words=page_words, earlier=earlier)
    menu = [schema(tool) for tool in tools]
    used: list[ToolUse] = []
    went_wrong = False
    for _ in range(MAX_ROUNDS):
        words: list[str] = []
        asked: ToolCalls | None = None
        async for piece in chat.chat_stream(model, messages, tools=menu, max_tokens=MAX_TOKENS):
            if isinstance(piece, ToolCalls):
                asked = piece
            else:
                words.append(piece.text)
                yield Text(piece.text)
        if asked is None:
            yield Done(_answer("".join(words).strip(), used, taken_from_page(page, question, used), went_wrong))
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
    yield Done(Answer(UNCLEAR, used, "unclear", examples=CANT_ANSWER_EXAMPLES))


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
    """Answered only when a tool's numbers are behind it. A tool call that went wrong with nothing read after it
    is unclear, not "can't answer": the question may be fine and only the model's try was bad."""
    if not text or (went_wrong and not used):
        return Answer(UNCLEAR, used, "unclear", examples=CANT_ANSWER_EXAMPLES)
    outcome: Outcome = "answered" if used else "cant_answer"
    if outcome == "cant_answer":
        return Answer(text, [], outcome, examples=CANT_ANSWER_EXAMPLES)
    return Answer(text, used, outcome, from_page=from_page, note=FOOTNOTE)


def _month_or_none(arguments: dict) -> dt.date | None:
    try:
        return month_of(arguments)
    except BadInput:
        return None
