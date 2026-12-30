from moneythread.coin.tools.tool import Tool, ToolContext
from moneythread.planning.models import RecurringStreamView
from moneythread.planning.recurring import load_recurring
from moneythread.platform.money_json import money

# The Recurring page's own words for how often a payment comes.
HOW_OFTEN = {"WEEKLY": "Weekly", "BIWEEKLY": "Every 2 weeks", "SEMI_MONTHLY": "Twice a month", "MONTHLY": "Monthly", "ANNUALLY": "Yearly"}


async def run(context: ToolContext, arguments: dict) -> dict:
    recurring = await load_recurring(context.database, context.user)
    return {
        "in_a_usual_month": {
            "coming_in": money(recurring.monthly_in),
            "going_out": money(abs(recurring.monthly_out)),
            # Worked out here because the model would otherwise subtract the two itself, and named for what it is because
            # it took the bills off a second time. Going out is negative.
            "left_after_these_bills": money(recurring.monthly_in + recurring.monthly_out),
        },
        "bills": [_payment(stream) for stream in recurring.streams if stream.average_amount < 0],
        "income": [_payment(stream) for stream in recurring.streams if stream.average_amount > 0],
    }


def _payment(stream: RecurringStreamView) -> dict:
    """Amounts without their sign: which list it's in says whether it goes out or comes in. The date in words, so the
    answer can say it as it is."""
    next_date = stream.predicted_next_date
    return {
        "name": stream.shown_name,
        "amount": money(abs(stream.average_amount)),
        "how_often": HOW_OFTEN.get(stream.frequency, "Irregular"),
        "next": f"{next_date:%A, %B} {next_date.day}, {next_date.year}" if next_date else None,
        "per_month": money(abs(stream.monthly_amount)) if stream.monthly_amount is not None else None,
        "what_for": stream.purpose,
    }


TOOL = Tool(
    name="recurring_bills",
    description=(
        "His recurring money as the Recurring page shows it: what comes in and goes out in a usual month, and "
        "what is left after these bills (not what is due soon), then each bill and subscription, and each paycheck or other "
        "regular income, with its usual amount, how often it comes, its next expected date (null when unknown), what "
        "it comes to per month and what_for: his own words for what it's for (null when he hasn't said)."
    ),
    page="Recurring",
    run=run,
)
