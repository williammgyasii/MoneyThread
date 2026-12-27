from dataclasses import replace
import datetime as dt
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.budgets.models import BudgetLine, BudgetSheet, TypeTotals, Unbudgeted
from moneythread.categories.models import Category
from moneythread.coin.tools import budget, category_totals, recurring_bills
from moneythread.coin.tools.tool import BadInput, ToolContext
from moneythread.planning.models import Recurring, RecurringStreamView
from moneythread.platform.models import User
from moneythread.transactions.models import CategoryTotal

pytestmark = pytest.mark.anyio

TODAY = dt.date(2026, 12, 12)
READER = User(id=uuid4(), email="reader@example.com")


def a_category(name: str, kind: str = "expense") -> Category:
    return Category(id=uuid4(), type=kind, name=name, color="slate", icon="tag", position=0, archived_at=None)  # type: ignore[arg-type]


def a_context(**overrides) -> ToolContext:
    return ToolContext(database=object(), user=READER, today=TODAY, **overrides)  # type: ignore[arg-type]


EATING_OUT, GROCERIES, PAY, SAVINGS = a_category("Eating out"), a_category("Groceries"), a_category("Paycheck", "income"), a_category("Savings", "transfer")


@pytest.fixture
def november(monkeypatch):
    """The Categories page's own numbers for November: what load_totals and load_categories give it."""
    asked = []

    async def load_totals(database, user, months):
        asked.append((user, months))
        return [
            CategoryTotal(EATING_OUT.id, "expense", Decimal("-214.60"), 9),
            CategoryTotal(GROCERIES.id, "expense", Decimal("-148.20"), 4),
            CategoryTotal(PAY.id, "income", Decimal("2400.00"), 2),
            CategoryTotal(SAVINGS.id, "transfer", Decimal("-500.00"), 1),
        ]

    async def load_categories(database, user):
        return [EATING_OUT, GROCERIES, PAY, SAVINGS]

    monkeypatch.setattr(category_totals, "load_totals", load_totals)
    monkeypatch.setattr(category_totals, "load_categories", load_categories)
    return asked


async def test_when_a_months_totals_are_asked_for_then_each_kind_comes_with_the_categories_pages_total_and_lines(november):
    result = await category_totals.TOOL.run(a_context(), {"month": "2026-11"})

    assert november == [(READER, (dt.date(2026, 11, 1),))]
    assert result == {
        "month": "2026-11",
        "spent": {
            "total": "362.80",
            "categories": [{"category": "Eating out", "amount": "214.60", "rows": 9}, {"category": "Groceries", "amount": "148.20", "rows": 4}],
        },
        "received": {"total": "2400.00", "categories": [{"category": "Paycheck", "amount": "2400.00", "rows": 2}]},
        "moved": {"total": "-500.00", "categories": [{"category": "Savings", "amount": "-500.00", "rows": 1}]},
        "received_less_spent": "2037.20",
    }


async def test_when_nothing_was_spent_in_a_month_then_the_spent_total_is_zero_not_missing(monkeypatch):
    async def load_totals(database, user, months):
        return [CategoryTotal(PAY.id, "income", Decimal("2400.00"), 2)]

    async def load_categories(database, user):
        return [PAY]

    monkeypatch.setattr(category_totals, "load_totals", load_totals)
    monkeypatch.setattr(category_totals, "load_categories", load_categories)

    result = await category_totals.TOOL.run(a_context(), {"month": "2026-11"})

    assert result["spent"] == {"total": "0.00", "categories": []}


async def test_when_the_month_ends_before_his_history_starts_then_the_tool_says_no_data_instead_of_nothing(november):
    result = await category_totals.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2026-03"})

    assert result == {"month": "2026-03", "no_data": "His history starts on November 23, 2026."}
    assert november == []


async def test_when_the_month_his_history_starts_in_is_asked_for_then_its_numbers_come(november):
    result = await category_totals.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2026-11"})

    assert result["spent"]["categories"][0]["amount"] == "214.60"


async def test_when_the_month_is_not_a_month_then_the_input_is_bad(november):
    with pytest.raises(BadInput):
        await category_totals.TOOL.run(a_context(), {"month": "last month"})


SHOPPING, OTHER_INCOME = a_category("Shopping"), a_category("Other income", "income")


@pytest.fixture
def december_budget(monkeypatch):
    """The Budget page's own sheet for December: what load_budget gives it."""
    asked = []

    async def load_budget(database, user, month, today):
        asked.append((user, month, today))
        return BudgetSheet(
            month=month,
            budgeted=[
                BudgetLine(EATING_OUT, Decimal("250.00"), Decimal("186.10"), Decimal("63.90"), "ahead"),
                BudgetLine(GROCERIES, Decimal("100.00"), Decimal("137.36"), Decimal("-37.36"), "over"),
                BudgetLine(PAY, Decimal("5000.00"), Decimal("4859.95"), Decimal("140.05"), "short"),
            ],
            not_budgeted=[Unbudgeted(SHOPPING, Decimal("186.89"), Decimal("150.00")), Unbudgeted(OTHER_INCOME, Decimal("35.53"), None)],
            expense=TypeTotals(Decimal("350.00"), Decimal("323.46"), Decimal("26.54")),
            income=TypeTotals(Decimal("5000.00"), Decimal("4859.95"), Decimal("140.05")),
        )

    monkeypatch.setattr(budget, "load_budget", load_budget)
    return asked


async def test_when_a_months_budget_is_asked_for_then_each_budget_comes_with_the_budget_pages_numbers(december_budget):
    result = await budget.TOOL.run(a_context(), {"month": "2026-12"})

    assert december_budget == [(READER, dt.date(2026, 12, 1), TODAY)]
    assert result == {
        "month": "2026-12",
        "spending": {"budgeted": "350.00", "spent_in_budgeted_categories": "323.46", "left": "26.54"},
        "income": {"budgeted": "5000.00", "received_in_budgeted_categories": "4859.95", "still_to_come": "140.05"},
        "budgets": [
            {"category": "Eating out", "kind": "spending", "budget": "250.00", "so_far": "186.10", "left": "63.90", "standing": "on pace to go over"},
            {"category": "Groceries", "kind": "spending", "budget": "100.00", "so_far": "137.36", "left": "-37.36", "standing": "over budget"},
            {"category": "Paycheck", "kind": "income", "budget": "5000.00", "so_far": "4859.95", "left": "140.05", "standing": "not all in yet"},
        ],
        "spent_without_a_budget": [{"category": "Shopping", "spent": "186.89"}],
        "received_without_a_budget": [{"category": "Other income", "received": "35.53"}],
    }


async def test_when_no_income_has_a_budget_then_the_tool_gives_what_came_in_and_no_income_total_of_zero(december_budget, monkeypatch):
    async def load_budget(database, user, month, today):
        nothing = TypeTotals(Decimal("0"), Decimal("0"), Decimal("0"))
        return BudgetSheet(month=month, budgeted=[], not_budgeted=[Unbudgeted(PAY, Decimal("4859.95"), None)], expense=nothing, income=nothing)

    monkeypatch.setattr(budget, "load_budget", load_budget)

    result = await budget.TOOL.run(a_context(), {"month": "2026-12"})

    assert result["received_without_a_budget"] == [{"category": "Paycheck", "received": "4859.95"}]
    assert (result["income"], result["spending"]) == ("no budgets set", "no budgets set")


async def test_when_the_budget_month_has_not_started_then_the_tool_says_so_instead_of_reading_it(december_budget):
    result = await budget.TOOL.run(a_context(), {"month": "2027-01"})

    assert result == {"month": "2027-01", "no_data": "That month hasn't started."}
    assert december_budget == []


async def test_when_the_budget_month_ends_before_his_history_starts_then_the_tool_says_no_data(december_budget):
    result = await budget.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2026-10"})

    assert result == {"month": "2026-10", "no_data": "His history starts on November 23, 2026."}
    assert december_budget == []


def a_stream(name: str | None, description: str, frequency: str, amount: str, monthly: str | None, next_date: dt.date | None) -> RecurringStreamView:
    return RecurringStreamView(
        id=uuid4(), account_name="Checking", direction="outflow" if amount.startswith("-") else "inflow", description=description,
        merchant_name=name, shown_name=name or description, frequency=frequency, average_amount=Decimal(amount), monthly_amount=None if monthly is None else Decimal(monthly),
        iso_currency_code="USD", last_date=dt.date(2026, 11, 20), predicted_next_date=next_date, category=None, category_detailed=None,
    )


@pytest.fixture
def his_recurring(monkeypatch):
    """The Recurring page's own list: what load_recurring gives it."""
    asked = []

    async def load_recurring(database, user):
        asked.append(user)
        return Recurring(
            streams=[
                replace(a_stream("Netflix", "NETFLIX.COM", "MONTHLY", "-15.49", "-15.49", dt.date(2026, 12, 20)), purpose="For my sister"),
                a_stream(None, "ACME PAYROLL", "BIWEEKLY", "2400.00", "5200.00", dt.date(2026, 12, 19)),
                a_stream("Gym", "GYM CO", "UNKNOWN", "-40.00", None, None),
            ],
            hidden=[a_stream("Old phone plan", "PHONE", "MONTHLY", "-60.00", "-60.00", None)],
            monthly_in=Decimal("5200.00"),
            monthly_out=Decimal("-15.49"),
        )

    monkeypatch.setattr(recurring_bills, "load_recurring", load_recurring)
    return asked


async def test_when_his_recurring_money_is_asked_for_then_each_bill_and_income_comes_as_the_recurring_page_shows_it(his_recurring):
    result = await recurring_bills.TOOL.run(a_context(), {})

    assert his_recurring == [READER]
    assert result == {
        "per_month_average": {"coming_in": "5200.00", "going_out": "15.49"},
        "bills": [
            {"name": "Netflix", "amount": "15.49", "how_often": "Monthly", "next": "Sunday, December 20, 2026", "per_month": "15.49", "what_for": "For my sister"},
            {"name": "Gym", "amount": "40.00", "how_often": "Irregular", "next": None, "per_month": None, "what_for": None},
        ],
        "income": [{"name": "ACME PAYROLL", "amount": "2400.00", "how_often": "Every 2 weeks", "next": "Saturday, December 19, 2026", "per_month": "5200.00", "what_for": None}],
    }


def test_when_the_recurring_tool_is_on_the_menu_then_it_needs_no_inputs_and_names_the_recurring_page():
    assert recurring_bills.TOOL.page == "Recurring"
    assert recurring_bills.TOOL.required == ()


def test_when_the_budget_tool_is_on_the_menu_then_its_numbers_are_named_as_the_budget_pages():
    assert budget.TOOL.page == "Budget"
    assert budget.TOOL.required == ("month",)
