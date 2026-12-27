from moneythread.coin.tools.rows import matching
from moneythread.coin.tools.tool import Tool, ToolContext


async def run(context: ToolContext, arguments: dict) -> dict:
    if context.page_query is None:
        return {"no_data": "He isn't looking at the Transactions page, so there are no rows on his page."}
    return await matching(context, context.page_query)


TOOL = Tool(
    name="page_rows",
    description=(
        'The rows on the Transactions page he is looking at, under its filters, for "these", "this list" or "what '
        'I\'m looking at". Use it for those words rather than searching again: it reads the page as he sees it. Gives '
        "the count and the money in and out of every row the filters keep, the first rows, and, when every row is "
        "shown, by_name with each name's money."
    ),
    page="Transactions",
    run=run,
)
