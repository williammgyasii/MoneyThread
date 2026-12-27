import datetime as dt
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from moneythread.banks.linking import unlink_bank
from moneythread.banks.plaid_client import Liabilities, PlaidError, RecurringStreams
from moneythread.banks.syncing import sync_bank_links
from moneythread.planning.liabilities import load_liabilities
from moneythread.planning.recurring import load_recurring
from moneythread.platform.tables import balance_snapshots, users
from tests.builders import cipher, ids, ledger_of, link, page, transactions_of
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_credit_card, plaid_stream, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

NOT_SUPPORTED = PlaidError("PRODUCTS_NOT_SUPPORTED", "liabilities is not supported")


async def a_bank_with_a_card(database, user):
    """A linked bank with a checking account and a credit card, and nothing else from Plaid yet."""
    token_cipher = cipher()
    item_id, account_id, _ = ids()
    card_id = f"{account_id}-cc"
    accounts = [plaid_account(account_id), plaid_account(card_id, type="credit", subtype="credit card", current=410, available=None)]
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=accounts)])
    linked = await link(plaid, token_cipher, database, user)
    return linked.bank_link, token_cipher, account_id, card_id


def resync(**plaid_answers) -> FakePlaid:
    return FakePlaid(sync_pages=[page(cursor="c2")], **plaid_answers)


async def test_when_a_bank_is_synced_then_its_credit_cards_bill_is_saved(database, new_user):
    user = await new_user()
    bank, token_cipher, _, card_id = await a_bank_with_a_card(database, user)

    await sync_bank_links(resync(liabilities={"credit": [plaid_credit_card(card_id)]}), token_cipher, database, [bank], live_balances=True)

    [bill] = await load_liabilities(database, user)
    assert (bill.kind, bill.institution_name) == ("credit", "First Platypus Bank")
    assert (bill.minimum_payment, bill.interest_rate_percent, bill.is_overdue) == (Decimal("35.00"), Decimal("29.990"), False)
    assert bill.next_payment_due_date is not None and bill.last_statement_balance == Decimal("640.50")


async def test_when_a_bank_is_linked_then_its_bills_come_with_the_first_sync(database, new_user):
    user = await new_user()
    item_id, account_id, _ = ids()
    card = plaid_account(account_id, type="credit", subtype="credit card", current=410, available=None)
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[card])], liabilities={"credit": [plaid_credit_card(account_id)]})

    await link(plaid, cipher(), database, user)

    assert [bill.kind for bill in await load_liabilities(database, user)] == ["credit"]


async def test_when_a_loan_has_no_transactions_then_its_account_comes_from_liabilities_with_its_bill(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    loan_id = f"{account_id}-loan"
    loan = plaid_account(loan_id, type="loan", subtype="student", current=18_400, available=None)
    student_loan = {"account_id": loan_id, "interest_rate_percentage": 5.25, "minimum_payment_amount": 210.1}

    await sync_bank_links(
        resync(liabilities=Liabilities(accounts=[loan], liabilities={"student": [student_loan]})), token_cipher, database, [bank], live_balances=True
    )

    saved = next(a for a in (await ledger_of(database, user)).accounts if a.type == "loan")
    assert (saved.current_balance, saved.balance_as_of) == (Decimal("-18400.00"), None)
    assert [(b.kind, b.minimum_payment) for b in await load_liabilities(database, user)] == [("student", Decimal("210.10"))]


async def test_when_live_balances_include_an_account_the_sync_did_not_then_it_is_added(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    mortgage = plaid_account(f"{account_id}-home", type="loan", subtype="mortgage", current=310_000, available=None)

    await sync_bank_links(resync(balances=[mortgage]), token_cipher, database, [bank], live_balances=True)

    saved = next(a for a in (await ledger_of(database, user)).accounts if a.subtype == "mortgage")
    assert saved.current_balance == Decimal("-310000.00") and saved.balance_as_of is not None


async def test_when_plaid_refuses_liabilities_then_transactions_still_sync_and_the_refusal_is_named(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    plaid = FakePlaid(
        sync_pages=[page(added=[plaid_transaction(f"{account_id}-t", account_id=account_id)], cursor="c2")],
        liabilities=NOT_SUPPORTED,
    )

    report = await sync_bank_links(plaid, token_cipher, database, [bank], live_balances=True)

    assert report.synced == [bank.id]
    assert report.unavailable == [(bank.id, "liabilities", "PRODUCTS_NOT_SUPPORTED")]
    assert len((await transactions_of(database, user))) == 1


async def test_when_plaid_refuses_liabilities_later_then_the_bill_saved_before_is_kept(database, new_user):
    user = await new_user()
    bank, token_cipher, _, card_id = await a_bank_with_a_card(database, user)
    await sync_bank_links(resync(liabilities={"credit": [plaid_credit_card(card_id)]}), token_cipher, database, [bank], live_balances=True)

    await sync_bank_links(resync(liabilities=NOT_SUPPORTED), token_cipher, database, [bank], live_balances=True)

    assert [bill.kind for bill in await load_liabilities(database, user)] == ["credit"]


async def test_when_a_card_is_paid_off_and_plaid_drops_it_then_its_bill_goes(database, new_user):
    user = await new_user()
    bank, token_cipher, _, card_id = await a_bank_with_a_card(database, user)
    await sync_bank_links(resync(liabilities={"credit": [plaid_credit_card(card_id)]}), token_cipher, database, [bank], live_balances=True)

    await sync_bank_links(resync(), token_cipher, database, [bank], live_balances=True)

    assert await load_liabilities(database, user) == []


async def test_when_live_balances_come_back_then_they_replace_the_cached_ones_with_the_time(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, card_id = await a_bank_with_a_card(database, user)
    live = [plaid_account(account_id, current=95.5, available=80), plaid_account(card_id, type="credit", current=450, available=None)]

    await sync_bank_links(resync(balances=live), token_cipher, database, [bank], live_balances=True)

    accounts = {account.type: account for account in (await ledger_of(database, user)).accounts}
    checking, card = accounts["depository"], accounts["credit"]
    assert (checking.current_balance, checking.available_balance) == (Decimal("95.50"), Decimal("80.00"))
    assert card.current_balance == Decimal("-450.00")
    assert checking.balance_as_of is not None and card.balance_as_of is not None


async def test_when_plaid_refuses_the_live_balance_then_the_cached_one_stays_without_a_time(database, new_user):
    user = await new_user()
    bank, token_cipher, _, _ = await a_bank_with_a_card(database, user)

    report = await sync_bank_links(resync(balances=PlaidError("PRODUCT_NOT_ENABLED", "no")), token_cipher, database, [bank], live_balances=True)

    assert report.unavailable == [(bank.id, "balance", "PRODUCT_NOT_ENABLED")]
    checking = next(a for a in (await ledger_of(database, user)).accounts if a.type == "depository")
    assert (checking.current_balance, checking.balance_as_of) == (Decimal("110.00"), None)


async def test_when_plaid_says_when_it_last_reached_the_bank_then_the_bank_keeps_it(database, new_user):
    user = await new_user()
    bank, token_cipher, _, _ = await a_bank_with_a_card(database, user)
    checked = dt.datetime(2026, 12, 5, 13, 52, tzinfo=dt.UTC)

    await sync_bank_links(resync(checked_at=checked), token_cipher, database, [bank], live_balances=True)

    [saved] = (await ledger_of(database, user)).bank_links
    assert saved.plaid_checked_at == checked


async def test_when_plaid_wont_say_when_it_last_reached_the_bank_then_the_last_known_time_stays(database, new_user):
    user = await new_user()
    bank, token_cipher, _, _ = await a_bank_with_a_card(database, user)
    checked = dt.datetime(2026, 12, 5, 13, 52, tzinfo=dt.UTC)
    await sync_bank_links(resync(checked_at=checked), token_cipher, database, [bank], live_balances=True)

    refused = await sync_bank_links(resync(checked_at=PlaidError("ITEM_NOT_FOUND", "no")), token_cipher, database, [bank], live_balances=True)
    silent = await sync_bank_links(resync(checked_at=None), token_cipher, database, [bank], live_balances=True)

    assert refused.synced == [bank.id] and refused.unavailable == [(bank.id, "item", "ITEM_NOT_FOUND")]
    assert silent.synced == [bank.id] and silent.unavailable == []
    [saved] = (await ledger_of(database, user)).bank_links
    assert saved.plaid_checked_at == checked


async def test_when_recurring_streams_come_back_then_they_are_listed_with_monthly_totals(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    suffix = account_id
    streams = RecurringStreams(
        inflow=[plaid_stream(f"pay-{suffix}", account_id=account_id, amount=-2500, frequency="BIWEEKLY", description="PAYROLL")],
        outflow=[
            plaid_stream(f"netflix-{suffix}", account_id=account_id, amount=15.49),
            plaid_stream(f"gym-{suffix}", account_id=account_id, amount=40, description="GYM", is_active=False),
            plaid_stream(f"guess-{suffix}", account_id=account_id, amount=9, status="TOMBSTONED"),
        ],
    )

    await sync_bank_links(resync(recurring=streams), token_cipher, database, [bank], live_balances=True)

    recurring = await load_recurring(database, user)
    assert [(s.direction, s.description, s.monthly_amount) for s in recurring.streams] == [
        ("inflow", "PAYROLL", Decimal("5416.67")),
        ("outflow", "NETFLIX.COM", Decimal("-15.49")),
    ]
    assert (recurring.monthly_in, recurring.monthly_out) == (Decimal("5416.67"), Decimal("-15.49"))


async def test_each_stream_carries_the_name_to_show_the_merchant_or_else_the_banks_text(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    streams = RecurringStreams(
        inflow=[plaid_stream(f"pay-{account_id}", account_id=account_id, amount=-2500, description="PAYROLL ACME", merchant_name=None)],
        outflow=[plaid_stream(f"netflix-{account_id}", account_id=account_id, amount=15.49)],
    )

    await sync_bank_links(resync(recurring=streams), token_cipher, database, [bank], live_balances=True)

    recurring = await load_recurring(database, user)
    assert [s.shown_name for s in recurring.streams] == ["PAYROLL ACME", "Netflix"]


async def test_when_a_stream_is_a_card_payment_then_it_is_left_out_of_recurring_and_its_totals(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    card_payment = {"primary": "LOAN_PAYMENTS", "detailed": "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT"}
    streams = RecurringStreams(
        inflow=[],
        outflow=[
            plaid_stream(f"netflix-{account_id}", account_id=account_id, amount=15.49),
            plaid_stream(f"card-{account_id}", account_id=account_id, amount=640.5, description="CARD PAYMENT",
                         personal_finance_category=card_payment),
        ],
    )

    await sync_bank_links(resync(recurring=streams), token_cipher, database, [bank], live_balances=True)

    recurring = await load_recurring(database, user)
    assert [s.description for s in recurring.streams] == ["NETFLIX.COM"]
    assert (recurring.monthly_in, recurring.monthly_out) == (Decimal("0.00"), Decimal("-15.49"))


async def test_when_a_stream_is_gone_from_plaid_then_it_is_no_longer_listed(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    netflix = RecurringStreams(inflow=[], outflow=[plaid_stream(f"netflix-{account_id}", account_id=account_id)])
    await sync_bank_links(resync(recurring=netflix), token_cipher, database, [bank], live_balances=True)

    await sync_bank_links(resync(), token_cipher, database, [bank], live_balances=True)

    assert (await load_recurring(database, user)).streams == []


async def test_when_someone_else_asks_then_they_see_none_of_my_bills_or_streams(database, new_user):
    owner, stranger = await new_user(), await new_user()
    bank, token_cipher, account_id, card_id = await a_bank_with_a_card(database, owner)
    streams = RecurringStreams(inflow=[], outflow=[plaid_stream(f"netflix-{account_id}", account_id=account_id)])
    await sync_bank_links(
        resync(liabilities={"credit": [plaid_credit_card(card_id)]}, recurring=streams), token_cipher, database, [bank], live_balances=True
    )

    assert await load_liabilities(database, stranger) == []
    assert (await load_recurring(database, stranger)).streams == []


def utc_today() -> dt.date:
    """Snapshots are kept by the database's day, which is UTC."""
    return dt.datetime.now(dt.UTC).date()


def snapshots_of(database, account_ids):
    def read(connection):
        statement = (
            select(balance_snapshots.c.account_id, balance_snapshots.c.day, balance_snapshots.c.current_balance)
            .where(balance_snapshots.c.account_id.in_(account_ids))
            .order_by(balance_snapshots.c.current_balance)
        )
        return [tuple(row) for row in connection.execute(statement)]

    return database.run(read)


async def test_when_a_bank_is_synced_then_each_accounts_balance_is_kept_for_the_day(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, card_id = await a_bank_with_a_card(database, user)
    balances = [plaid_account(account_id, current=250), plaid_account(card_id, type="credit", subtype="credit card", current=90, available=None)]

    await sync_bank_links(resync(balances=balances), token_cipher, database, [bank], live_balances=True)

    accounts = {a.type: a.id for a in (await ledger_of(database, user)).accounts}
    today = utc_today()
    assert await snapshots_of(database, list(accounts.values())) == [
        (accounts["credit"], today, Decimal("-90.00")),
        (accounts["depository"], today, Decimal("250.00")),
    ]


async def test_when_a_bank_is_synced_twice_in_a_day_then_the_day_keeps_the_latest_balance(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)

    await sync_bank_links(resync(balances=[plaid_account(account_id, current=250)]), token_cipher, database, [bank], live_balances=True)
    await sync_bank_links(resync(balances=[plaid_account(account_id, current=300)]), token_cipher, database, [bank], live_balances=True)

    checking = next(a.id for a in (await ledger_of(database, user)).accounts if a.type == "depository")
    assert [(day, balance) for _, day, balance in await snapshots_of(database, [checking])] == [(utc_today(), Decimal("300.00"))]


async def test_when_a_bank_is_unlinked_then_its_balance_history_goes_with_it(database, new_user):
    user = await new_user()
    bank, token_cipher, _, _ = await a_bank_with_a_card(database, user)
    account_ids = [a.id for a in (await ledger_of(database, user)).accounts]
    assert len(await snapshots_of(database, account_ids)) == 2

    await unlink_bank(FakePlaid(), token_cipher, database, user, bank.id)

    assert await snapshots_of(database, account_ids) == []


async def test_when_the_readers_history_starts_on_a_day_then_a_sync_keeps_only_rows_from_that_day_on(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, _ = await a_bank_with_a_card(database, user)
    await database.run(lambda connection: connection.execute(update(users).where(users.c.id == user.id).values(history_starts_on=dt.date(2026, 11, 23))))
    sent = [
        plaid_transaction(f"{account_id}-old", account_id=account_id, date="2026-11-22"),
        plaid_transaction(f"{account_id}-new", account_id=account_id, date="2026-11-23"),
    ]

    await sync_bank_links(FakePlaid(sync_pages=[page(added=sent, cursor="c2")]), token_cipher, database, [bank], live_balances=True)

    assert [t.date for t in await transactions_of(database, user)] == [dt.date(2026, 11, 23)]
