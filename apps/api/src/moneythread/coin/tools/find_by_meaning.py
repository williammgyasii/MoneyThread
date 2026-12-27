from moneythread.coin.tools.rows import added_up, matching, row_json
from moneythread.coin.tools.tool import MONTH_INPUT, BadInput, Tool, ToolContext, month_of, no_data
from moneythread.meaning.finding import find_similar
from moneythread.transactions.models import TransactionQuery


async def run(context: ToolContext, arguments: dict) -> dict:
    """Both halves of the Transactions page's search: what its letters find, then, apart, what they missed that
    means the same thing."""
    words = arguments.get("words")
    if not isinstance(words, str) or not words.strip():
        raise BadInput("words must say what to look for")
    months = (month_of(arguments),) if "month" in arguments else ()
    for month in months:
        if (nothing := no_data(context, month)) is not None:
            return nothing
    query = TransactionQuery(search=words.strip(), months=months)
    found = {"by_words": await matching(context, query)}
    if context.meaning is not None:
        model, index = context.meaning
        extra = await find_similar(context.database, model, index, context.user, query)
        found["also_by_meaning"] = added_up(extra) | {"rows": [row_json(row) for row in extra]}
    return found


TOOL = Tool(
    name="find_by_meaning",
    description=(
        "Find his transactions by what they were, in his own words, the way the Transactions page's search does: "
        '"uber", "that dinner with Ama", "flights home". Use it when the question is about particular payments or '
        'a merchant rather than a whole category; not for "these" on his page, which page_rows reads. by_words is '
        "what the words' letters match: the count and the money in and out of every match, the first rows, and, when "
        "every match is shown, by_name with each name's money. by_words' total is the answer for the words; by_name "
        "only breaks it down. "
        "also_by_meaning, when present, is more rows that mean the "
        "same but are named differently, added up apart; count them in only when they are what was asked about."
    ),
    page="Search",
    run=run,
    inputs={
        "words": {"type": "string", "description": "What to look for, in his words."},
        "month": MONTH_INPUT | {"description": "Only this calendar month, as YYYY-MM; leave out to search every month."},
    },
    required=("words",),
)
