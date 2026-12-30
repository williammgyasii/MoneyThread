from dataclasses import replace

from moneythread.categories.listing import load_categories
from moneythread.categories.models import Category
from moneythread.coin.tools.rows import matching
from moneythread.coin.tools.tool import MONTH_INPUT, BadInput, Tool, ToolContext, month_of, no_data, part_month
from moneythread.transactions.models import TransactionQuery, TransactionSort


async def run(context: ToolContext, arguments: dict) -> dict:
    month = month_of(arguments)
    if (nothing := no_data(context, month)) is not None:
        return nothing
    category = _named(await load_categories(context.database, context.user), arguments.get("category"))
    # Only the first rows are named, so the largest come first; money out is negative and sorts the other way.
    settled = TransactionQuery(
        sort=TransactionSort.AMOUNT,
        descending=category.type == "income",
        category_ids=(category.id,),
        months=(month,),
        # The Categories page doesn't count a pending charge, so this total doesn't either; they come apart.
        pending=False,
    )
    found = {"month": f"{month:%Y-%m}", "category": category.name} | part_month(context, month) | await matching(context, settled)
    pending = await matching(context, replace(settled, pending=True))
    return found | {"still_pending": pending} if pending["count"] else found


def _named(categories: list[Category], given: object) -> Category:
    """The model only sees names, so it asks by name; the exact one wins over the same name in another case."""
    name = given.strip() if isinstance(given, str) else ""
    same = [category for category in categories if category.name.casefold() == name.casefold()]
    if not same:
        raise BadInput(f"category must be one of his: {', '.join(category.name for category in categories)}")
    return next((category for category in same if category.name == name), same[0])


TOOL = Tool(
    name="category_rows",
    description=(
        "What is inside one category in one calendar month: how many payments, the money in and out of all of them, "
        "and the 20 largest with date, name and amount (added up by name when there are no more than that). "
        "still_pending holds charges that haven't settled: they are not in the money above, nor in category_totals. "
        "Use it when he asks what is in a category, or when a category is large and its name doesn't say what the "
        "money went on (Other, Shopping, transfers)."
    ),
    page="Transactions",
    run=run,
    inputs={
        "category": {"type": "string", "description": "The category's name, as category_totals gives it."},
        "month": MONTH_INPUT,
    },
    required=("category", "month"),
)
