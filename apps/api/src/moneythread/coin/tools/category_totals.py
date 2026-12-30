import datetime as dt
from decimal import Decimal
from uuid import UUID

from moneythread.categories.listing import load_categories
from moneythread.categories.models import CategoryType
from moneythread.categories.totals import load_totals, total_of
from moneythread.coin.tools.rows import row_json
from moneythread.coin.tools.tool import MONTH_INPUT, Tool, ToolContext, month_of, no_data, part_month
from moneythread.platform.money_json import money
from moneythread.transactions.listing import load_transactions_page
from moneythread.transactions.models import TransactionQuery, TransactionSort

# The biggest spending categories name what they went on, and how many payments each names.
OPENED = 5
NAMED = 3


async def run(context: ToolContext, arguments: dict) -> dict:
    month = month_of(arguments)
    if (nothing := no_data(context, month)) is not None:
        return nothing
    totals = await load_totals(context.database, context.user, (month,))
    names = {category.id: category.name for category in await load_categories(context.database, context.user)}

    largest = await _largest_payments(context, month)
    opened = [t.category_id for t in totals if t.type == "expense"][:OPENED]

    def shown(amount: Decimal, sign: int) -> str | None:
        # Zero turned around is -0, which would read "-0.00"; adding zero makes it plain zero.
        return money(amount * sign + 0)

    def kind(of: CategoryType, sign: int) -> dict:
        return {
            "total": shown(total_of(totals, of), sign),
            "categories": [
                {"category": names.get(t.category_id, "Uncategorized"), "amount": shown(t.total, sign), "rows": t.count}
                | ({"largest": largest[t.category_id]} if t.category_id in opened and t.category_id in largest else {})
                for t in totals
                if t.type == of
            ],
        }

    return {
        "month": f"{month:%Y-%m}",
        **part_month(context, month),
        "spent": kind("expense", -1),
        "received": kind("income", 1),
        "moved": kind("transfer", 1),
        # Worked out here because the model would otherwise subtract the two itself. Spending is negative.
        "left_after_spending_and_bills": money(total_of(totals, "income") + total_of(totals, "expense")),
    }


async def _largest_payments(context: ToolContext, month: dt.date) -> dict[UUID, list[dict]]:
    """Each category's largest payments. They come with the totals because the model can't be relied on to open a
    category whose name says nothing ("Other"), and it's one read here against one more model turn there."""
    query = TransactionQuery(sort=TransactionSort.AMOUNT, descending=False, page_size=200, months=(month,), pending=False)
    page = await load_transactions_page(context.database, context.user, query)
    largest: dict[UUID, list[dict]] = {}
    for row in page.transactions:
        named = largest.setdefault(row.filed.id, []) if row.filed and row.amount < 0 else None
        if named is not None and len(named) < NAMED:
            named.append({key: value for key, value in row_json(row).items() if key in ("date", "name", "amount")})
    return largest


TOOL = Tool(
    name="category_totals",
    description=(
        "One calendar month as the Categories page shows it: the total spent and each expense category "
        "(the five biggest with their largest payments, so you can say what the money went on), the total received and "
        "each income category, and the total moved between his own accounts and each transfer category. "
        "left_after_spending_and_bills is what was left after spending (negative when more was spent), moves left out."
    ),
    page="Categories",
    run=run,
    inputs={"month": MONTH_INPUT},
    required=("month",),
)
