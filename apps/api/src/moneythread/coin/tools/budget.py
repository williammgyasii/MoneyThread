from moneythread.budgets.budgeting import load_budget
from moneythread.budgets.models import Standing
from moneythread.coin.tools.tool import MONTH_INPUT, Tool, ToolContext, month_of, no_data
from moneythread.platform.money_json import money

# The Budget page's own words for where a budget stands.
STANDING_WORDS: dict[Standing, str] = {
    "on_track": "on track",
    "ahead": "on pace to go over",
    "over": "over budget",
    "reached": "all in",
    "short": "not all in yet",
}

# Instead of totals of zero, which would read as nothing spent or received.
NO_BUDGETS = "no budgets set"


async def run(context: ToolContext, arguments: dict) -> dict:
    month = month_of(arguments)
    if month > context.today.replace(day=1):
        return {"month": f"{month:%Y-%m}", "no_data": "That month hasn't started."}
    if (nothing := no_data(context, month)) is not None:
        return nothing
    sheet = await load_budget(context.database, context.user, month, context.today)
    kinds = {line.category.type for line in sheet.budgeted}
    return {
        "month": f"{month:%Y-%m}",
        "spending": {
            "budgeted": money(sheet.expense.budgeted),
            "spent_in_budgeted_categories": money(sheet.expense.actual),
            "left": money(sheet.expense.left),
        }
        if "expense" in kinds
        else NO_BUDGETS,
        "income": {
            "budgeted": money(sheet.income.budgeted),
            "received_in_budgeted_categories": money(sheet.income.actual),
            "still_to_come": money(sheet.income.left),
        }
        if "income" in kinds
        else NO_BUDGETS,
        "budgets": [
            {
                "category": line.category.name,
                "kind": "income" if line.category.type == "income" else "spending",
                "budget": money(line.amount),
                "so_far": money(line.actual),
                "left": money(line.left),
                "standing": STANDING_WORDS[line.standing],
            }
            for line in sheet.budgeted
        ],
        "spent_without_a_budget": [{"category": row.category.name, "spent": money(row.actual)} for row in sheet.not_budgeted if row.category.type == "expense"],
        "received_without_a_budget": [{"category": row.category.name, "received": money(row.actual)} for row in sheet.not_budgeted if row.category.type == "income"],
    }


TOOL = Tool(
    name="budget",
    description=(
        "One calendar month as the Budget page shows it: the total budgeted, spent and left for spending, and "
        "budgeted, received and still to come for income; then each budgeted category with its budget, what went "
        "out or came in so far, what's left (negative when over) and where it stands; then what was spent and "
        "received in categories with no budget, which the totals leave out."
    ),
    page="Budget",
    run=run,
    inputs={"month": MONTH_INPUT},
    required=("month",),
)
