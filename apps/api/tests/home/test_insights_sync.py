import datetime as dt
from decimal import Decimal

import pytest
from sqlalchemy import insert

from moneythread.banks.plaid_client import RecurringStreams
from moneythread.categories import categories_store
from moneythread.categories.picking import pick_category
from moneythread.home.calendar import load_calendar
from moneythread.home.cash_flow import load_cash_flow
from moneythread.home.dashboard import load_dashboard
from moneythread.home.models import CalendarItem, CategoryAmount, MonthFlow
from moneythread.home.net_worth_history import load_net_worth_history
from moneythread.home.spending import load_spending
from moneythread.planning.recurring import load_recurring
from moneythread.platform.tables import balance_snapshots
from tests.builders import cipher, ids, ledger_of, link, page, transactions_of
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_credit_card, plaid_stream, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

D = dt.date
TODAY = D(2026, 12, 3)
ZERO = Decimal("0.00")


def spent(transaction_id: str, account_id: str, amount: float, date: str, primary: str, detailed: str, **overrides):
    return plaid_transaction(
        transaction_id,
        account_id=account_id,
        amount=amount,
        date=date,
        personal_finance_category={"primary": primary, "detailed": detailed},
        **overrides,
    )


async def a_bank_with_history(database, user):
    """Six months of a checking account: a payroll, groceries, a ride, and three things cash flow must leave out."""
    item_id, account_id, txn = ids()
    card_id = f"{account_id}-cc"
    added = [
        spent(f"{txn}-1", account_id, 5.40, "2026-11-30", "TRANSPORTATION", "TRANSPORTATION_TAXIS_AND_RIDE_SHARES"),
        spent(f"{txn}-2", account_id, -2500, "2026-11-29", "INCOME", "INCOME_WAGES"),
        spent(f"{txn}-3", account_id, 80, "2026-10-15", "FOOD_AND_DRINK", "FOOD_AND_DRINK_GROCERIES"),
        spent(f"{txn}-4", account_id, 20, "2026-12-02", "FOOD_AND_DRINK", "FOOD_AND_DRINK_GROCERIES"),
        spent(f"{txn}-5", account_id, 12, "2026-12-01", "FOOD_AND_DRINK", "FOOD_AND_DRINK_RESTAURANT"),
        spent(f"{txn}-6", account_id, 300, "2026-11-20", "TRANSFER_OUT", "TRANSFER_OUT_SAVINGS"),
        spent(f"{txn}-7", account_id, 4, "2026-11-28", "FOOD_AND_DRINK", "FOOD_AND_DRINK_COFFEE", pending=True),
        spent(f"{txn}-8", account_id, 999, "2026-05-31", "SHOPPING", "GENERAL_MERCHANDISE_OTHER"),
        spent(f"{txn}-9", account_id, -7, "2026-12-02", "FOOD_AND_DRINK", "FOOD_AND_DRINK_GROCERIES", name="Refund"),
    ]
    accounts = [plaid_account(account_id), plaid_account(card_id, type="credit", subtype="credit card", current=410, available=None)]
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[page(added=added, accounts=accounts)],
        liabilities={"credit": [plaid_credit_card(card_id)]},
        recurring=RecurringStreams(
            inflow=[],
            outflow=[
                plaid_stream(f"{txn}-netflix", account_id=account_id, transaction_ids=[f"{txn}-5"]),
                plaid_stream(
                    f"{txn}-card", account_id=account_id, amount=640.5, description="CARD PAYMENT", merchant_name=None,
                    predicted_next_date="2026-12-09",
                    personal_finance_category={"primary": "LOAN_PAYMENTS", "detailed": "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT"},
                ),
            ],
        ),
    )
    await link(plaid, cipher(), database, user)


@pytest.fixture
async def user_with_history(database, new_user):
    user = await new_user()
    await a_bank_with_history(database, user)
    await a_bank_with_history(database, await new_user())
    return user


async def test_when_cash_flow_is_loaded_then_each_of_six_months_has_its_money_in_and_out(database, user_with_history):
    months = await load_cash_flow(database, user_with_history, TODAY)

    assert months == [
        MonthFlow(D(2026, 7, 1), ZERO, ZERO),
        MonthFlow(D(2026, 8, 1), ZERO, ZERO),
        MonthFlow(D(2026, 9, 1), ZERO, ZERO),
        MonthFlow(D(2026, 10, 1), ZERO, Decimal("-80.00")),
        MonthFlow(D(2026, 11, 1), Decimal("2500.00"), Decimal("-5.40")),
        MonthFlow(D(2026, 12, 1), Decimal("7.00"), Decimal("-32.00")),
    ]


async def category_named(database, user, name: str):
    listed = await database.run(lambda connection: categories_store.list_categories(connection, user.id))
    return next(category.id for category in listed if category.name == name)


async def test_when_spending_is_loaded_then_it_is_this_months_expenses_by_his_category_with_refunds_taken_off(
    database, user_with_history
):
    spending = await load_spending(database, user_with_history, TODAY)

    groceries = await category_named(database, user_with_history, "Groceries")
    eating_out = await category_named(database, user_with_history, "Eating out")
    assert (spending.month, spending.total) == (D(2026, 12, 1), Decimal("-25.00"))
    assert spending.categories == [CategoryAmount(groceries, Decimal("-13.00")), CategoryAmount(eating_out, Decimal("-12.00"))]


async def test_when_a_month_had_a_transfer_a_pending_charge_and_pay_then_spending_counts_none_of_them(
    database, user_with_history
):
    spending = await load_spending(database, user_with_history, D(2026, 11, 30))

    transport = await category_named(database, user_with_history, "Transport")
    assert spending.categories == [CategoryAmount(transport, Decimal("-5.40"))]


async def test_when_he_files_plaids_transfer_as_spending_and_a_ride_as_a_transfer_then_home_follows_his_categories(
    database, user_with_history
):
    user = user_with_history
    rows = {row.amount: row.id for row in await transactions_of(database, user)}
    listed = await database.run(lambda connection: categories_store.list_categories(connection, user.id))
    transfers = next(category.id for category in listed if category.type == "transfer")
    await pick_category(database, user, rows[Decimal("-300.00")], await category_named(database, user, "Entertainment"))
    await pick_category(database, user, rows[Decimal("-5.40")], transfers)

    november = next(month for month in await load_cash_flow(database, user, TODAY) if month.month == D(2026, 11, 1))
    spent_on = {day.date: day.spent for day in await load_calendar(database, user, D(2026, 11, 1), TODAY)}

    assert (november.money_in, november.money_out) == (Decimal("2500.00"), Decimal("-300.00"))
    assert (spent_on.get(D(2026, 11, 20)), spent_on.get(D(2026, 11, 30))) == (Decimal("-300.00"), None)


async def test_when_nothing_is_linked_then_cash_flow_is_six_empty_months_and_nothing_was_spent(database, new_user):
    user = await new_user()

    months = await load_cash_flow(database, user, TODAY)
    spending = await load_spending(database, user, TODAY)

    assert [(m.money_in, m.money_out) for m in months] == [(ZERO, ZERO)] * 6
    assert (spending.total, spending.categories) == (ZERO, [])


async def test_when_the_calendar_is_loaded_then_it_has_the_card_bill_each_payment_made_and_each_stream_still_due_but_no_transfers(
    database, user_with_history
):
    days = await load_calendar(database, user_with_history, D(2026, 12, 1), TODAY)
    named = {c.name: c.id for c in await database.run(lambda connection: categories_store.list_categories(connection, user_with_history.id))}
    [netflix] = [s for s in (await load_recurring(database, user_with_history)).streams if s.merchant_name == "Netflix"]
    paid_on_the_1st = next(row.id for row in await transactions_of(database, user_with_history) if row.amount == Decimal("-12.00"))

    assert [(day.date, day.items) for day in days if day.items] == [
        (D(2026, 12, 1), [CalendarItem("recurring", "Netflix", Decimal("-12.00"), named["Entertainment"], netflix.id, "paid", paid_on_the_1st)]),
        (D(2026, 12, 4), [CalendarItem("bill", "Plaid Checking", Decimal("-35.00"))]),
        (D(2026, 12, 15), [CalendarItem("recurring", "Netflix", Decimal("-15.49"), named["Entertainment"], netflix.id, "upcoming")]),
    ]


async def test_when_the_calendar_is_loaded_then_each_day_so_far_has_what_was_spent_and_a_refund_does_not_lower_it(
    database, user_with_history
):
    days = await load_calendar(database, user_with_history, D(2026, 12, 1), TODAY)

    assert [(day.date, day.spent) for day in days if day.spent is not None] == [
        (D(2026, 12, 1), Decimal("-12.00")),
        (D(2026, 12, 2), Decimal("-20.00")),
    ]


async def test_when_the_calendar_is_loaded_for_a_day_still_to_come_then_nothing_has_been_spent_on_it(
    database, user_with_history
):
    days = await load_calendar(database, user_with_history, D(2026, 12, 1), D(2026, 12, 1))

    assert [day.date for day in days if day.spent is not None] == [D(2026, 12, 1)]


async def test_when_net_worth_history_is_loaded_then_today_is_the_dashboards_net_worth_and_the_past_walks_back(
    database, user_with_history
):
    accounts = {a.type: a.id for a in (await ledger_of(database, user_with_history)).accounts}
    await keep_snapshot(database, accounts["depository"], D(2026, 11, 28), "60.00")
    worth = await load_dashboard(database, user_with_history)

    history = await load_net_worth_history(database, user_with_history, "1W", TODAY)

    by_day = {p.date: p for p in history.points}
    assert (by_day[TODAY].net_worth, by_day[TODAY].estimated) == (worth.net_worth, False)
    assert [p.date for p in history.points] == [TODAY - dt.timedelta(days=7 - i) for i in range(8)]
    # Checking is 110 today. Walking back undoes Dec 2 (-20 groceries, +7 refund) and Dec 1 (-12): 135 on Nov 30.
    # The kept Nov 28 checking balance (60) is real; the card has no kept day, so that day is still estimated.
    assert by_day[D(2026, 11, 30)].net_worth == Decimal("135.00") - Decimal("410.00")
    assert by_day[D(2026, 11, 28)].net_worth == Decimal("60.00") - Decimal("410.00")
    assert by_day[D(2026, 11, 28)].estimated is True


async def keep_snapshot(database, account_id, day: dt.date, balance: str):
    await database.run(
        lambda connection: connection.execute(
            insert(balance_snapshots).values(account_id=account_id, day=day, current_balance=Decimal(balance))
        )
    )
