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
from moneythread.transactions.models import CategoryTotal, FiledCategory, TransactionSort, TransactionsPage, TransactionView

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


@pytest.fixture(autouse=True)
def payments(monkeypatch):
    """The month's settled payments, largest first, as the Transactions page gives them; none unless a test adds some."""
    given: dict = {"rows": [], "asked": []}

    async def load_transactions_page(database, user, query):
        given["asked"].append(query)
        return TransactionsPage(transactions=given["rows"], total=len(given["rows"]), next_cursor=None)

    monkeypatch.setattr(category_totals, "load_transactions_page", load_transactions_page)
    return given


def a_payment(category: Category, name: str, amount: str) -> TransactionView:
    return TransactionView(
        id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
        institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 11, 25),
        authorized_date=None, name=name, merchant_name=None, shown_name=name, amount=Decimal(amount), iso_currency_code="USD",
        category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="online", balance_after=None,
        first_seen_at=None, datetime=None, authorized_datetime=None, category_set_by="plaid", rule_clash=None,
        filed=FiledCategory(id=category.id, name=category.name, type=category.type, color=category.color, icon=category.icon),
    )


async def test_when_a_months_totals_are_asked_for_then_a_big_category_says_what_its_three_largest_payments_were(november, payments):
    """So Coin can say what is behind a category without having to think of opening it."""
    payments["rows"] = [
        a_payment(EATING_OUT, "Harbor Grill", "-90.00"),
        a_payment(GROCERIES, "Corner Market", "-80.00"),
        a_payment(EATING_OUT, "Noodle Bar", "-60.00"),
        a_payment(EATING_OUT, "Cafe Lune", "-40.00"),
        a_payment(EATING_OUT, "Taco Cart", "-24.60"),
    ]

    result = await category_totals.TOOL.run(a_context(), {"month": "2026-11"})

    [query] = payments["asked"]
    assert (query.months, query.pending, query.sort, query.descending) == ((dt.date(2026, 11, 1),), False, TransactionSort.AMOUNT, False)
    eating_out, groceries = result["spent"]["categories"]
    assert [(row["name"], row["amount"]) for row in eating_out["largest"]] == [("Harbor Grill", "90.00"), ("Noodle Bar", "60.00"), ("Cafe Lune", "40.00")]
    assert groceries["largest"] == [{"date": "Wednesday, November 25, 2026", "name": "Corner Market", "amount": "80.00"}]
    assert "largest" not in result["received"]["categories"][0]


async def test_when_there_are_many_categories_then_only_the_five_biggest_name_their_payments(monkeypatch, payments):
    many = [a_category(f"Category {n}") for n in range(7)]

    async def load_totals(database, user, months):
        return [CategoryTotal(c.id, "expense", Decimal(n - 100), 1) for n, c in enumerate(many)]

    async def load_categories(database, user):
        return many

    monkeypatch.setattr(category_totals, "load_totals", load_totals)
    monkeypatch.setattr(category_totals, "load_categories", load_categories)
    payments["rows"] = [a_payment(c, "Shop", str(n - 100)) for n, c in enumerate(many)]

    result = await category_totals.TOOL.run(a_context(), {"month": "2026-11"})

    assert ["largest" in line for line in result["spent"]["categories"]] == [True] * 5 + [False] * 2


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
        "left_after_spending_and_bills": "2037.20",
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


async def test_when_the_model_picks_the_wrong_year_then_it_is_told_which_month_he_most_likely_means(november):
    """It once read November 2023 for "in November"."""
    result = await category_totals.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2023-11"})

    assert result == {
        "month": "2023-11",
        "no_data": "His history starts on November 23, 2026.",
        "if_he_named_no_year": "He means 2026-11. Read that month.",
    }


async def test_when_the_month_his_history_starts_in_is_asked_for_then_its_numbers_come(november):
    result = await category_totals.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2026-11"})

    assert result["spent"]["categories"][0]["amount"] == "214.60"


async def test_when_his_history_starts_partway_through_the_month_then_the_model_is_told_it_is_only_part_of_one(november):
    """A week of November set against a whole December would look like he spent far more."""
    result = await category_totals.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"month": "2026-11"})

    assert result["only_part_of_the_month"] == "His history starts on November 23, 2026. Say so before comparing this month with another."


@pytest.mark.parametrize("starts", [dt.date(2026, 11, 1), dt.date(2026, 10, 9), None])
async def test_when_his_history_covers_the_whole_month_then_nothing_is_said_about_it(november, starts):
    result = await category_totals.TOOL.run(a_context(history_starts_on=starts), {"month": "2026-11"})

    assert "only_part_of_the_month" not in result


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
        "in_a_usual_month": {"coming_in": "5200.00", "going_out": "15.49", "left_after_these_bills": "5184.51"},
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
