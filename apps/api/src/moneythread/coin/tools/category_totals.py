from decimal import Decimal

from moneythread.categories.listing import load_categories
from moneythread.categories.models import CategoryType
from moneythread.categories.totals import load_totals, total_of
from moneythread.coin.tools.tool import MONTH_INPUT, Tool, ToolContext, month_of, no_data
from moneythread.platform.money_json import money


async def run(context: ToolContext, arguments: dict) -> dict:
    month = month_of(arguments)
    if (nothing := no_data(context, month)) is not None:
        return nothing
    totals = await load_totals(context.database, context.user, (month,))
    names = {category.id: category.name for category in await load_categories(context.database, context.user)}

    def shown(amount: Decimal, sign: int) -> str | None:
        # Zero turned around is -0, which would read "-0.00"; adding zero makes it plain zero.
        return money(amount * sign + 0)

    def kind(of: CategoryType, sign: int) -> dict:
        return {
            "total": shown(total_of(totals, of), sign),
            "categories": [
                {"category": names.get(t.category_id, "Uncategorized"), "amount": shown(t.total, sign), "rows": t.count}
                for t in totals
                if t.type == of
            ],
        }

    return {
        "month": f"{month:%Y-%m}",
        "spent": kind("expense", -1),
        "received": kind("income", 1),
        "moved": kind("transfer", 1),
        # Worked out here because the model would otherwise subtract the two itself. Spending is negative.
        "received_less_spent": money(total_of(totals, "income") + total_of(totals, "expense")),
    }


TOOL = Tool(
    name="category_totals",
    description=(
        "One calendar month as the Categories page shows it: the total spent and each expense category, the total "
        "received and each income category, and the total moved between his own accounts and each transfer category. "
        "received_less_spent is what was left after spending (negative when more was spent), moves left out."
    ),
    page="Categories",
    run=run,
    inputs={"month": MONTH_INPUT},
    required=("month",),
)
