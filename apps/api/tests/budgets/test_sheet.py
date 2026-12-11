import datetime as dt
from decimal import Decimal
from uuid import uuid4

from moneythread.budgets.sheet import budget_sheet
from moneythread.categories.models import Category
from moneythread.transactions.models import CategoryTotal

DEC = dt.date(2026, 12, 1)
DEC_10 = dt.date(2026, 12, 10)


def a_category(name: str, type: str = "expense", *, budget: str | None = None, archived: bool = False, position: int = 0) -> Category:
    return Category(
        id=uuid4(),
        type=type,  # type: ignore[arg-type]
        name=name,
        color="#ea7a1a",
        icon="circle",
        position=position,
        archived_at=dt.datetime(2026, 12, 1, tzinfo=dt.UTC) if archived else None,
        monthly_budget=Decimal(budget) if budget is not None else None,
    )


def total(category: Category, amount: str, count: int = 1) -> CategoryTotal:
    return CategoryTotal(category_id=category.id, type=category.type, total=Decimal(amount), count=count)


EATING_OUT = a_category("Eating out", budget="300.00", position=1)
TRANSPORT = a_category("Transport", budget="250.00", position=2)
GROCERIES = a_category("Groceries", position=3)
PAYCHECK = a_category("Paycheck", "income", budget="4800.00")
SAVINGS = a_category("Between my accounts", "transfer", budget="100.00")


def sheet(categories, totals, last_month=(), today=DEC_10, month=DEC):
    return budget_sheet(list(categories), list(totals), list(last_month), month=month, today=today)


def test_a_budgeted_expense_reads_spent_of_budget_and_whats_left():
    [line] = sheet([EATING_OUT], [total(EATING_OUT, "-186.10", 9)]).budgeted

    assert (line.category, line.amount, line.actual, line.left) == (EATING_OUT, Decimal("300.00"), Decimal("186.10"), Decimal("113.90"))


def test_each_line_says_where_it_stands_on_the_day_shown():
    lines = sheet([EATING_OUT, TRANSPORT, PAYCHECK], [total(EATING_OUT, "-186.10"), total(TRANSPORT, "-20.00"), total(PAYCHECK, "2400.00")]).budgeted

    assert [(line.category.name, line.standing) for line in lines] == [("Paycheck", "short"), ("Eating out", "ahead"), ("Transport", "on_track")]


def test_this_month_suggests_the_larger_of_last_month_and_so_far_for_each_category_with_no_budget():
    salary = a_category("Salary", "income")
    rows = sheet([GROCERIES, salary], [total(GROCERIES, "-148.20"), total(salary, "900.00")], last_month=[total(GROCERIES, "-41.10"), total(salary, "2400.00")]).not_budgeted

    assert [(row.category.name, row.suggested) for row in rows] == [("Salary", Decimal("2400")), ("Groceries", Decimal("149"))]


def test_a_category_with_nothing_in_either_month_has_no_suggestion():
    [row] = sheet([GROCERIES], []).not_budgeted

    assert row.suggested is None


def test_a_past_month_suggests_nothing():
    [row] = sheet([GROCERIES], [total(GROCERIES, "-148.20")], month=dt.date(2026, 11, 1)).not_budgeted

    assert row.suggested is None


def test_a_past_month_is_never_ahead():
    [line] = sheet([EATING_OUT], [total(EATING_OUT, "-250.00")], month=dt.date(2026, 11, 1)).budgeted

    assert line.standing == "on_track"


def test_an_overspent_expense_has_a_negative_left():
    [line] = sheet([TRANSPORT], [total(TRANSPORT, "-261.40")]).budgeted

    assert line.left == Decimal("-11.40")


def test_a_refund_heavy_month_reads_as_negative_spend():
    [line] = sheet([EATING_OUT], [total(EATING_OUT, "40.00")]).budgeted

    assert (line.actual, line.left) == (Decimal("-40.00"), Decimal("340.00"))


def test_a_budgeted_category_with_no_rows_has_spent_nothing():
    [line] = sheet([EATING_OUT], []).budgeted

    assert (line.actual, line.left) == (Decimal("0.00"), Decimal("300.00"))


def test_income_reads_received_of_expected():
    [line] = sheet([PAYCHECK], [total(PAYCHECK, "2400.00")]).budgeted

    assert (line.actual, line.left) == (Decimal("2400.00"), Decimal("2400.00"))


def test_a_category_with_no_budget_is_listed_as_not_budgeted_with_its_spend():
    result = sheet([EATING_OUT, GROCERIES], [total(GROCERIES, "-148.20")])

    assert [line.category for line in result.budgeted] == [EATING_OUT]
    assert [(row.category, row.actual) for row in result.not_budgeted] == [(GROCERIES, Decimal("148.20"))]


def test_transfer_and_archived_categories_are_left_off_the_page():
    coffee = a_category("Coffee", budget="60.00", archived=True)
    lounge = a_category("Lounge", archived=True)

    result = sheet([SAVINGS, coffee, lounge, EATING_OUT], [total(SAVINGS, "-100.00"), total(coffee, "-20.00")])

    assert [line.category for line in result.budgeted] == [EATING_OUT]
    assert result.not_budgeted == []


def test_income_comes_before_expenses_and_each_keeps_the_readers_order():
    result = sheet([TRANSPORT, EATING_OUT, PAYCHECK], [])

    assert [line.category for line in result.budgeted] == [PAYCHECK, TRANSPORT, EATING_OUT]


def test_not_budgeted_lists_income_first_then_the_biggest_spend():
    shopping, side_job = a_category("Shopping"), a_category("Side job", "income")

    result = sheet([shopping, GROCERIES, side_job], [total(shopping, "-20.00"), total(GROCERIES, "-148.20")])

    assert [row.category for row in result.not_budgeted] == [side_job, GROCERIES, shopping]


def test_totals_add_up_the_budgeted_rows_only():
    result = sheet(
        [EATING_OUT, TRANSPORT, GROCERIES, PAYCHECK],
        [total(EATING_OUT, "-186.10"), total(TRANSPORT, "-261.40"), total(GROCERIES, "-148.20"), total(PAYCHECK, "2400.00")],
    )

    assert (result.expense.budgeted, result.expense.actual, result.expense.left) == (Decimal("550.00"), Decimal("447.50"), Decimal("102.50"))
    assert (result.income.budgeted, result.income.actual, result.income.left) == (Decimal("4800.00"), Decimal("2400.00"), Decimal("2400.00"))


def test_the_sheet_names_its_month():
    assert sheet([], []).month == DEC
