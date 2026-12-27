import datetime as dt
from datetime import date
from decimal import Decimal

import pytest

from moneythread.banks import sync_store
from moneythread.categories import categories_store
from moneythread.categories.refiling import refile
from moneythread.transactions import transactions_store
from moneythread.platform.weeks import week_span
from moneythread.transactions.listing import load_by_ids, load_transaction_detail, load_transactions_page, load_week_totals
from moneythread.transactions.models import CategoryCount, DayTotal, Direction, MerchantTotal, MonthTotal, TransactionQuery, TransactionSort
from tests.builders import a_bank_link, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def a_bank_with(database, user, *transactions):
    """One checking account holding `transactions`, given as (name, merchant, amount, date)."""
    link = await a_bank_link(database, user, unique("tx"))
    account_id = unique("acct")
    upserts = [
        a_transaction(unique("t"), account_id, name=name, merchant_name=merchant, amount=Decimal(amount), date=day)
        for name, merchant, amount, day in transactions
    ]
    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id, mask="4321")], upserts))
    )
    return account_id, link


def page_of(database, user, query: TransactionQuery):
    return database.run(lambda connection: transactions_store.list_page(connection, user.id, query))


def shown(page) -> list[str]:
    return [transaction.merchant_name or transaction.name for transaction in page.transactions]


SHOP = [
    ("UBER 063015", "Uber", "-5.40", date(2026, 11, 30)),
    ("PAYROLL ACME", None, "2500.00", date(2026, 11, 29)),
    ("NETFLIX.COM", "Netflix", "-15.49", date(2026, 12, 2)),
    ("whole foods #10", "Whole Foods", "-82.10", date(2026, 12, 1)),
    ("UBER EATS", "Uber Eats", "-23.00", date(2026, 12, 3)),
]


async def test_when_the_first_page_is_asked_for_then_it_is_newest_first_with_where_each_came_from(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)

    page = await page_of(database, user, TransactionQuery(page_size=50))

    assert shown(page) == ["Uber Eats", "Netflix", "Whole Foods", "Uber", "PAYROLL ACME"]
    first = page.transactions[0]
    assert (first.account_name, first.account_mask, first.institution_name) == ("Plaid Checking", "4321", "First Platypus Bank")
    assert first.category_detailed == "TRANSPORTATION_TAXIS_AND_RIDE_SHARES"
    assert page.total == 5 and page.next_cursor is None


async def test_each_row_carries_the_name_to_show_the_merchant_or_else_the_banks_text(database, new_user):
    user = await new_user()
    await a_bank_with(
        database, user,
        ("UBER 063015", "Uber", "-5.40", date(2026, 11, 30)),
        ("PAYROLL ACME", None, "2500.00", date(2026, 11, 29)),
        ("CORNER STORE 22", "   ", "-3.10", date(2026, 11, 28)),
    )

    page = await page_of(database, user, TransactionQuery(page_size=50))

    assert [row.shown_name for row in page.transactions] == ["Uber", "PAYROLL ACME", "CORNER STORE 22"]


async def test_when_pages_are_walked_then_every_row_comes_once_and_the_last_page_says_so(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)

    first = await page_of(database, user, TransactionQuery(page_size=2))
    second = await page_of(database, user, TransactionQuery(page_size=2, after=first.next_cursor))
    third = await page_of(database, user, TransactionQuery(page_size=2, after=second.next_cursor))

    assert shown(first) + shown(second) + shown(third) == ["Uber Eats", "Netflix", "Whole Foods", "Uber", "PAYROLL ACME"]
    assert [first.total, second.total, third.total] == [5, 5, 5]
    assert first.next_cursor is not None and second.next_cursor is not None and third.next_cursor is None


async def test_when_a_sync_adds_rows_between_pages_then_the_next_page_has_no_repeats(database, new_user):
    user = await new_user()
    account_id, link = await a_bank_with(database, user, *SHOP)
    first = await page_of(database, user, TransactionQuery(page_size=2))

    newest = a_transaction(unique("t"), account_id, name="COFFEE", merchant_name="Blue Bottle", date=date(2026, 12, 4))
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes(upserts=[newest])))
    second = await page_of(database, user, TransactionQuery(page_size=2, after=first.next_cursor))

    assert shown(second) == ["Whole Foods", "Uber"]


@pytest.mark.parametrize(
    ("sort", "descending", "expected"),
    [
        (TransactionSort.AMOUNT, True, ["PAYROLL ACME", "Uber", "Netflix", "Uber Eats", "Whole Foods"]),
        (TransactionSort.AMOUNT, False, ["Whole Foods", "Uber Eats", "Netflix", "Uber", "PAYROLL ACME"]),
        (TransactionSort.NAME, False, ["Netflix", "PAYROLL ACME", "Uber", "Uber Eats", "Whole Foods"]),
        (TransactionSort.DATE, False, ["PAYROLL ACME", "Uber", "Whole Foods", "Netflix", "Uber Eats"]),
    ],
)
async def test_when_sorted_then_pages_follow_that_order(database, new_user, sort, descending, expected):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)

    first = await page_of(database, user, TransactionQuery(sort=sort, descending=descending, page_size=3))
    rest = await page_of(database, user, TransactionQuery(sort=sort, descending=descending, page_size=3, after=first.next_cursor))

    assert shown(first) + shown(rest) == expected


async def test_when_two_rows_tie_on_the_sort_then_paging_still_splits_them_cleanly(database, new_user):
    user = await new_user()
    same_day = date(2026, 12, 1)
    await a_bank_with(database, user, *[(f"TIE {n}", None, "-1.00", same_day) for n in range(5)])

    first = await page_of(database, user, TransactionQuery(sort=TransactionSort.AMOUNT, page_size=2))
    second = await page_of(database, user, TransactionQuery(sort=TransactionSort.AMOUNT, page_size=2, after=first.next_cursor))
    third = await page_of(database, user, TransactionQuery(sort=TransactionSort.AMOUNT, page_size=2, after=second.next_cursor))

    assert sorted(shown(first) + shown(second) + shown(third)) == [f"TIE {n}" for n in range(5)]


async def test_when_searched_then_it_matches_the_name_or_merchant_ignoring_case(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)

    by_merchant = await page_of(database, user, TransactionQuery(search="uber"))
    by_name = await page_of(database, user, TransactionQuery(search="acme"))

    assert shown(by_merchant) == ["Uber Eats", "Uber"] and by_merchant.total == 2
    assert shown(by_name) == ["PAYROLL ACME"] and by_name.total == 1


async def test_when_the_search_holds_like_wildcards_then_they_are_matched_as_text(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *SHOP, ("50% OFF SALE", None, "-9.99", date(2026, 11, 1)))

    page = await page_of(database, user, TransactionQuery(search="%"))

    assert shown(page) == ["50% OFF SALE"]


async def test_when_another_user_asks_then_the_page_is_empty(database, new_user):
    owner, stranger = await new_user(), await new_user()
    await a_bank_with(database, owner, *SHOP)

    page = await page_of(database, stranger, TransactionQuery())

    assert page.transactions == [] and page.total == 0 and page.next_cursor is None


async def test_when_a_row_has_a_logo_then_the_page_carries_it_and_which_bank_it_came_from(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("tx"))
    account_id = unique("acct")
    logo = "https://plaid-merchant-logos.plaid.com/uber_1060.png"
    upsert = a_transaction(unique("t"), account_id, logo_url=logo, payment_channel="in store")
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [upsert])))

    [row] = (await page_of(database, user, TransactionQuery())).transactions

    assert (row.logo_url, row.bank_link_id) == (logo, link.id)


async def an_account_with(database, user, account, *transactions):
    """`account` holding `transactions`, given as (name, amount, date, overrides)."""
    link = await a_bank_link(database, user, unique("bal"))
    upserts = [
        a_transaction(unique("t"), account.plaid_account_id, name=name, merchant_name=None, amount=Decimal(amount), date=day, **extra)
        for name, amount, day, extra in transactions
    ]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([account], upserts)))


def balances(page) -> dict[str, Decimal | None]:
    return {transaction.name: transaction.balance_after for transaction in page.transactions}


SPENDING = [
    ("COFFEE", "-5.40", date(2026, 11, 28), {}),
    ("PAYROLL", "2500.00", date(2026, 11, 29), {}),
    ("NETFLIX", "-15.49", date(2026, 11, 30), {}),
]


async def test_when_a_checking_accounts_rows_are_listed_then_each_carries_the_balance_just_after_it(database, new_user):
    user = await new_user()
    await an_account_with(database, user, an_account(unique("acct"), current_balance=Decimal("110.00")), *SPENDING)

    page = await page_of(database, user, TransactionQuery())

    assert balances(page) == {"NETFLIX": Decimal("110.00"), "PAYROLL": Decimal("125.49"), "COFFEE": Decimal("-2374.51")}


async def test_when_a_row_is_pending_then_it_has_no_balance_and_the_settled_rows_ignore_it(database, new_user):
    user = await new_user()
    pending = ("HOTEL HOLD", "-200.00", date(2026, 12, 1), {"pending": True})
    await an_account_with(database, user, an_account(unique("acct"), current_balance=Decimal("110.00")), *SPENDING, pending)

    page = await page_of(database, user, TransactionQuery())

    assert balances(page)["HOTEL HOLD"] is None
    assert balances(page)["NETFLIX"] == Decimal("110.00")


async def test_when_the_account_is_a_credit_card_then_the_balance_after_is_what_was_owed(database, new_user):
    user = await new_user()
    card = an_account(unique("acct"), type="credit", subtype="credit card", current_balance=Decimal("-410.00"))
    await an_account_with(
        database, user, card, ("BOOKS", "-30.00", date(2026, 11, 29), {}), ("SHOES", "-20.00", date(2026, 11, 30), {})
    )

    page = await page_of(database, user, TransactionQuery())

    assert balances(page) == {"SHOES": Decimal("-410.00"), "BOOKS": Decimal("-390.00")}


async def test_when_the_account_is_a_loan_then_rows_have_no_balance(database, new_user):
    user = await new_user()
    loan = an_account(unique("acct"), type="loan", subtype="student", current_balance=Decimal("-65262.00"))
    await an_account_with(database, user, loan, ("LOAN PAYMENT", "300.00", date(2026, 11, 30), {}))

    page = await page_of(database, user, TransactionQuery())

    assert balances(page) == {"LOAN PAYMENT": None}


async def test_when_a_search_hides_later_rows_then_the_balance_still_counts_them(database, new_user):
    user = await new_user()
    await an_account_with(database, user, an_account(unique("acct"), current_balance=Decimal("110.00")), *SPENDING)

    page = await page_of(database, user, TransactionQuery(search="payroll"))

    assert balances(page) == {"PAYROLL": Decimal("125.49")}


async def test_when_two_rows_share_a_day_then_the_later_time_is_the_newer_balance(database, new_user):
    user = await new_user()
    day = date(2026, 11, 30)
    morning = {"datetime": dt.datetime(2026, 11, 30, 9, 0, tzinfo=dt.UTC)}
    evening = {"datetime": dt.datetime(2026, 11, 30, 18, 0, tzinfo=dt.UTC)}
    await an_account_with(
        database,
        user,
        an_account(unique("acct"), current_balance=Decimal("100.00")),
        ("DINNER", "-40.00", day, evening),
        ("BREAKFAST", "-10.00", day, morning),
    )

    page = await page_of(database, user, TransactionQuery())

    assert balances(page) == {"DINNER": Decimal("100.00"), "BREAKFAST": Decimal("140.00")}


async def test_when_rows_are_listed_then_each_carries_the_time_the_bank_gave(database, new_user):
    user = await new_user()
    paid = dt.datetime(2026, 12, 5, 14, 12, tzinfo=dt.UTC)
    await an_account_with(
        database,
        user,
        an_account(unique("acct")),
        ("BLUE BOTTLE", "-6.50", date(2026, 12, 5), {"authorized_datetime": paid}),
        ("BOFA CHECK", "-20.00", date(2026, 12, 4), {}),
    )

    page = await page_of(database, user, TransactionQuery())

    assert {row.name: row.authorized_datetime for row in page.transactions} == {"BLUE BOTTLE": paid, "BOFA CHECK": None}


async def two_accounts(database, user, *, filed=True):
    """A checking account and a card on one bank, with a mix of rows; `filed=False` stops before the refile a sync runs."""
    link = await a_bank_link(database, user, unique("f"))
    checking, card = unique("acct"), unique("acct")
    rows = [
        a_transaction(unique("t"), checking, name="PAYROLL", merchant_name=None, amount=Decimal("2500.00"), date=date(2026, 11, 1),
                      category="INCOME", category_detailed="INCOME_WAGES"),
        a_transaction(unique("t"), checking, name="RENT", merchant_name=None, amount=Decimal("-1500.00"), date=date(2026, 11, 3),
                      category="RENT_AND_UTILITIES", category_detailed="RENT_AND_UTILITIES_RENT"),
        a_transaction(unique("t"), checking, name="TO SAVINGS", merchant_name=None, amount=Decimal("-200.00"), date=date(2026, 11, 5),
                      category="TRANSFER_OUT", category_detailed="TRANSFER_OUT_SAVINGS"),
        a_transaction(unique("t"), card, name="COFFEE", merchant_name=None, amount=Decimal("-4.50"), date=date(2026, 11, 10),
                      category="FOOD_AND_DRINK", category_detailed="FOOD_AND_DRINK_COFFEE"),
        a_transaction(unique("t"), card, name="LUNCH", merchant_name=None, amount=Decimal("-12.00"), date=date(2026, 11, 20),
                      category="FOOD_AND_DRINK", category_detailed="FOOD_AND_DRINK_RESTAURANT", pending=True),
        a_transaction(unique("t"), card, name="MYSTERY", merchant_name=None, amount=Decimal("-1.00"), date=date(2026, 11, 21),
                      category=None, category_detailed=None),
    ]
    accounts = [an_account(checking), an_account(card, name="Card", type="credit", current_balance=Decimal("-50.00"))]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes(accounts, rows)))
    if filed:
        await database.run(lambda connection: refile(connection, user.id))
    ids = await database.run(lambda connection: sync_store.account_ids_for_bank(connection, link.id))
    return ids[checking], ids[card]


def names(page) -> set[str]:
    return {transaction.name for transaction in page.transactions}


async def test_when_filtered_to_one_account_then_only_its_rows_show_and_the_total_agrees(database, new_user):
    user = await new_user()
    _, card = await two_accounts(database, user)

    page = await page_of(database, user, TransactionQuery(account_ids=(card,)))

    assert names(page) == {"COFFEE", "LUNCH", "MYSTERY"} and page.total == 3


async def test_when_filtered_to_categories_then_rows_in_any_of_them_show(database, new_user):
    user = await new_user()
    await two_accounts(database, user)

    every = (await page_of(database, user, TransactionQuery())).transactions
    wanted = {row.filed.id for row in every if row.name in ("PAYROLL", "RENT") and row.filed}

    page = await page_of(database, user, TransactionQuery(category_ids=tuple(wanted)))

    assert names(page) == {"PAYROLL", "RENT"}


@pytest.mark.parametrize(
    ("direction", "expected"),
    [(Direction.IN, {"PAYROLL"}), (Direction.OUT, {"RENT", "TO SAVINGS", "COFFEE", "LUNCH", "MYSTERY"})],
)
async def test_when_filtered_by_direction_then_only_money_in_or_out_shows(database, new_user, direction, expected):
    user = await new_user()
    await two_accounts(database, user)

    page = await page_of(database, user, TransactionQuery(direction=direction))

    assert names(page) == expected


@pytest.mark.parametrize(("pending", "expected"), [(True, {"LUNCH"}), (False, {"PAYROLL", "RENT", "TO SAVINGS", "COFFEE", "MYSTERY"})])
async def test_when_filtered_by_pending_then_only_those_show(database, new_user, pending, expected):
    user = await new_user()
    await two_accounts(database, user)

    page = await page_of(database, user, TransactionQuery(pending=pending))

    assert names(page) == expected


@pytest.mark.parametrize(
    ("months", "expected"),
    [
        ((date(2026, 12, 1),), {"NETFLIX.COM", "whole foods #10", "UBER EATS"}),
        ((date(2026, 11, 1),), {"UBER 063015", "PAYROLL ACME"}),
        ((date(2026, 12, 1), date(2026, 11, 1)), {"UBER 063015", "PAYROLL ACME", "NETFLIX.COM", "whole foods #10", "UBER EATS"}),
        ((date(2026, 10, 1),), set()),
    ],
)
async def test_when_filtered_by_months_then_only_rows_in_them_show(database, new_user, months, expected):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)

    page = await page_of(database, user, TransactionQuery(months=months))

    assert names(page) == expected


@pytest.mark.parametrize("filed", [True, False])
async def test_when_own_transfers_are_hidden_then_moves_between_accounts_go_but_uncategorised_rows_stay(database, new_user, filed):
    user = await new_user()
    await two_accounts(database, user, filed=filed)

    page = await page_of(database, user, TransactionQuery(hide_own_transfers=True))

    assert names(page) == {"PAYROLL", "RENT", "COFFEE", "LUNCH", "MYSTERY"}


async def test_when_filters_and_a_search_combine_then_rows_must_match_all(database, new_user):
    user = await new_user()
    checking, _ = await two_accounts(database, user)

    page = await page_of(database, user, TransactionQuery(search="n", account_ids=(checking,), direction=Direction.OUT))

    assert names(page) == {"RENT", "TO SAVINGS"} and page.total == 2


async def test_when_filter_choices_are_asked_for_then_they_are_the_users_accounts_and_categories_by_count(database, new_user):
    user, stranger = await new_user(), await new_user()
    checking, card = await two_accounts(database, user)
    await two_accounts(database, stranger)

    facets = await database.run(lambda connection: transactions_store.list_facets(connection, user.id, ()))

    assert {account.id for account in facets.accounts} == {checking, card}
    every = (await page_of(database, user, TransactionQuery())).transactions
    filed_in = [row.filed.id for row in every if row.filed]
    assert len(filed_in) == 6
    assert sorted(facets.categories, key=lambda c: str(c.category_id)) == sorted(
        (CategoryCount(category_id, filed_in.count(category_id)) for category_id in set(filed_in)), key=lambda c: str(c.category_id)
    )


async def test_when_months_are_tagged_then_the_category_counts_are_only_theirs(database, new_user):
    user = await new_user()
    await two_accounts(database, user)

    def facets_in(*months):
        return database.run(lambda connection: transactions_store.list_facets(connection, user.id, months))

    november, october = await facets_in(date(2026, 11, 1)), await facets_in(date(2026, 10, 1))

    assert sum(category.count for category in november.categories) == 6
    assert october.categories == [] and len(october.accounts) == 2


NOV, DEC = date(2026, 11, 1), date(2026, 12, 1)


async def eating_out(database, user):
    """Eating out in November and December: Chipotle twice, Uber Eats, and a stall Plaid has no merchant for; a
    pending Chipotle and a Groceries row besides. Returns Eating out's id."""
    link = await a_bank_link(database, user, unique("f"))
    account = unique("acct")
    food = lambda detailed: {"category": "FOOD_AND_DRINK", "category_detailed": detailed}  # noqa: E731
    rows = [
        a_transaction(unique("t"), account, name="CHIPOTLE 0412", merchant_name="Chipotle", amount=Decimal("-10.00"),
                      date=date(2026, 11, 2), **food("FOOD_AND_DRINK_RESTAURANT")),
        a_transaction(unique("t"), account, name="CHIPOTLE 0412", merchant_name="Chipotle", amount=Decimal("-12.00"),
                      date=date(2026, 12, 3), **food("FOOD_AND_DRINK_RESTAURANT")),
        a_transaction(unique("t"), account, name="UBER EATS", merchant_name="Uber Eats", amount=Decimal("-30.00"),
                      date=date(2026, 12, 4), **food("FOOD_AND_DRINK_RESTAURANT")),
        a_transaction(unique("t"), account, name="TACO STAND", merchant_name=None, amount=Decimal("-4.00"),
                      date=date(2026, 12, 6), **food("FOOD_AND_DRINK_RESTAURANT")),
        a_transaction(unique("t"), account, name="CHIPOTLE 0412", merchant_name="Chipotle", amount=Decimal("-99.00"),
                      date=date(2026, 12, 7), pending=True, **food("FOOD_AND_DRINK_RESTAURANT")),
        a_transaction(unique("t"), account, name="WHOLE FOODS", merchant_name="Whole Foods", amount=Decimal("-50.00"),
                      date=date(2026, 12, 1), **food("FOOD_AND_DRINK_GROCERIES")),
    ]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account)], rows)))
    await database.run(lambda connection: refile(connection, user.id))
    listed = await database.run(lambda connection: categories_store.list_categories(connection, user.id))
    return next(category.id for category in listed if category.name == "Eating out")


@pytest.mark.parametrize(
    "months, expected",
    [
        ((NOV, DEC), [MonthTotal(NOV, Decimal("-10.00"), 1), MonthTotal(DEC, Decimal("-46.00"), 3)]),
        ((), [MonthTotal(NOV, Decimal("-10.00"), 1), MonthTotal(DEC, Decimal("-46.00"), 3)]),
        ((DEC,), [MonthTotal(DEC, Decimal("-46.00"), 3)]),
    ],
)
async def test_when_a_category_is_added_up_by_month_then_each_month_sums_its_settled_rows_oldest_first(database, new_user, months, expected):
    user = await new_user()
    category_id = await eating_out(database, user)

    by_month = await database.run(lambda connection: transactions_store.category_by_month(connection, user.id, category_id, months))

    assert by_month == expected


async def test_when_someone_else_adds_up_a_category_then_they_get_nothing(database, new_user):
    owner, stranger = await new_user(), await new_user()
    category_id = await eating_out(database, owner)

    def asked_by(user):
        return database.run(lambda connection: (
            transactions_store.category_by_month(connection, user.id, category_id, ()),
            transactions_store.top_merchants(connection, user.id, category_id, (), keep=5),
        ))

    assert await asked_by(stranger) == ([], [])


async def test_when_merchants_are_ranked_then_the_biggest_come_first_named_as_the_table_names_a_row(database, new_user):
    user = await new_user()
    category_id = await eating_out(database, user)

    def top(months, keep):
        return database.run(lambda connection: transactions_store.top_merchants(connection, user.id, category_id, months, keep=keep))

    assert await top((NOV, DEC), 5) == [
        MerchantTotal("Uber Eats", Decimal("-30.00"), 1),
        MerchantTotal("Chipotle", Decimal("-22.00"), 2),
        MerchantTotal("TACO STAND", Decimal("-4.00"), 1),
    ]
    assert await top((NOV,), 2) == [MerchantTotal("Chipotle", Decimal("-10.00"), 1)]
    assert [merchant.name for merchant in await top((), 2)] == ["Uber Eats", "Chipotle"]


def detail_of(database, user, transaction_id):
    return database.run(lambda connection: transactions_store.get_detail(connection, user.id, transaction_id))


async def test_when_one_row_is_asked_for_then_it_has_everything_kept_and_the_balance_before_and_after(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("d"))
    account_id = unique("acct")
    kept = a_transaction(
        unique("t"),
        account_id,
        amount=Decimal("-26.94"),
        datetime=dt.datetime(2026, 11, 30, 18, 4, tzinfo=dt.UTC),
        payment_channel="in store",
        website="uber.com",
        category_confidence="VERY_HIGH",
        original_description="UBER *TRIP 063015",
        location={"city": "San Francisco", "region": "CA"},
        payment_meta={"payment_method": "card"},
        counterparties=[{"name": "Uber", "type": "merchant"}],
    )
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [kept])))
    [row] = (await page_of(database, user, TransactionQuery())).transactions

    detail = await detail_of(database, user, row.id)

    assert detail is not None and detail.row == row
    assert (detail.balance_before, detail.row.balance_after) == (Decimal("136.94"), Decimal("110.00"))
    assert (detail.account_type, detail.account_subtype) == ("depository", "checking")
    assert detail.row.datetime == dt.datetime(2026, 11, 30, 18, 4, tzinfo=dt.UTC)
    assert (detail.website, detail.category_confidence, detail.original_description) == ("uber.com", "VERY_HIGH", "UBER *TRIP 063015")
    assert detail.location == {"city": "San Francisco", "region": "CA"}
    assert detail.counterparties == [{"name": "Uber", "type": "merchant"}]


async def test_when_one_pending_row_is_asked_for_then_it_has_no_balances(database, new_user):
    user = await new_user()
    await an_account_with(database, user, an_account(unique("acct")), ("HOLD", "-20.00", date(2026, 12, 1), {"pending": True}))
    [row] = (await page_of(database, user, TransactionQuery())).transactions

    detail = await detail_of(database, user, row.id)

    assert detail is not None and (detail.balance_before, detail.row.balance_after) == (None, None)


async def test_when_someone_else_asks_for_a_row_then_there_is_none(database, new_user):
    owner, stranger = await new_user(), await new_user()
    await a_bank_with(database, owner, *SHOP)
    [row, *_] = (await page_of(database, owner, TransactionQuery())).transactions

    assert await detail_of(database, stranger, row.id) is None


async def test_when_plaid_changes_a_row_then_it_keeps_when_it_was_first_seen_and_the_detail_says_when_it_changed(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("d"))
    account_id, transaction_id = unique("acct"), unique("t")
    await database.run(
        lambda connection: sync_store.apply_sync(
            connection, link.id, changes([an_account(account_id)], [a_transaction(transaction_id, account_id, pending=True)])
        )
    )
    [first] = (await page_of(database, user, TransactionQuery())).transactions

    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([], [a_transaction(transaction_id, account_id, pending=False)]))
    )
    [row] = (await page_of(database, user, TransactionQuery())).transactions
    detail = await detail_of(database, user, row.id)

    assert first.first_seen_at is not None and row.first_seen_at == first.first_seen_at
    assert detail is not None and detail.changed_at > row.first_seen_at


TO_SAVINGS = {"category": "TRANSFER_OUT", "category_detailed": "TRANSFER_OUT_SAVINGS"}
FROM_CHECKING = {"category": "TRANSFER_IN", "category_detailed": "TRANSFER_IN_SAVINGS"}


async def checking_and_savings(database, user, *rows):
    """A checking and a savings account on one bank; `rows` as (name, "checking" or "savings", amount, day, overrides)."""
    link = await a_bank_link(database, user, unique("mv"))
    ids = {"checking": unique("acct"), "savings": unique("acct")}
    savings = an_account(ids["savings"], name="SoFi Savings", mask="8238", subtype="savings")
    upserts = [
        a_transaction(unique("t"), ids[where], name=name, merchant_name=None, amount=Decimal(amount), date=date(2026, 11, day), **extra)
        for name, where, amount, day, extra in rows
    ]
    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(ids["checking"]), savings], upserts))
    )


def counterparts(page) -> dict[str, str | None]:
    by_id = {transaction.id: transaction.name for transaction in page.transactions}
    return {t.name: by_id.get(t.counterpart.id) if t.counterpart else None for t in page.transactions}


async def test_when_money_moves_between_own_accounts_then_each_side_names_the_other_and_its_account(database, new_user):
    user = await new_user()
    await checking_and_savings(
        database, user, ("TO SAVINGS", "checking", "-200.00", 5, TO_SAVINGS), ("FROM CHECKING", "savings", "200.00", 6, FROM_CHECKING)
    )

    page = await load_transactions_page(database, user, TransactionQuery())

    assert counterparts(page) == {"TO SAVINGS": "FROM CHECKING", "FROM CHECKING": "TO SAVINGS"}
    out = next(t for t in page.transactions if t.name == "TO SAVINGS")
    assert out.counterpart is not None and (out.counterpart.account_name, out.counterpart.account_mask) == ("SoFi Savings", "8238")
    detail = await load_transaction_detail(database, user, out.id)
    assert detail is not None and detail.row.counterpart == out.counterpart


async def test_when_only_one_side_is_on_the_page_then_it_still_names_the_other(database, new_user):
    user = await new_user()
    await checking_and_savings(
        database, user, ("TO SAVINGS", "checking", "-200.00", 5, TO_SAVINGS), ("FROM CHECKING", "savings", "200.00", 6, FROM_CHECKING)
    )

    [out] = (await load_transactions_page(database, user, TransactionQuery(search="to savings"))).transactions

    assert out.counterpart is not None and out.counterpart.account_name == "SoFi Savings"


async def test_when_the_other_side_is_too_far_or_different_or_unrelated_then_nothing_pairs(database, new_user):
    user, stranger = await new_user(), await new_user()
    await checking_and_savings(
        database,
        user,
        ("TOO FAR", "checking", "-50.00", 1, TO_SAVINGS),
        ("FAR IN", "savings", "50.00", 5, FROM_CHECKING),
        ("OTHER AMOUNT", "checking", "-60.00", 10, TO_SAVINGS),
        ("SIXTY ONE", "savings", "61.00", 10, FROM_CHECKING),
        ("SAME ACCOUNT", "checking", "-70.00", 15, TO_SAVINGS),
        ("SAME BACK", "checking", "70.00", 15, {}),
        ("NOT A MOVE", "checking", "-80.00", 20, {}),
        ("REFUND", "savings", "80.00", 20, {}),
        ("STILL PENDING", "checking", "-90.00", 25, {**TO_SAVINGS, "pending": True}),
        ("PENDING IN", "savings", "90.00", 25, FROM_CHECKING),
    )
    await checking_and_savings(database, stranger, ("THEIRS", "savings", "50.00", 2, FROM_CHECKING))

    page = await load_transactions_page(database, user, TransactionQuery())

    assert set(counterparts(page).values()) == {None}


async def test_when_rows_are_loaded_by_id_then_only_his_kept_ones_inside_the_filters_come_back_in_the_order_asked(database, new_user):
    user, stranger = await new_user(), await new_user()
    await a_bank_with(database, user, *SHOP)
    await a_bank_with(database, stranger, ("LYFT RIDE", "Lyft", "-9.00", date(2026, 12, 2)))
    every = {t.merchant_name or t.name: t.id for t in (await page_of(database, user, TransactionQuery(page_size=50))).transactions}
    theirs = (await page_of(database, stranger, TransactionQuery(page_size=50))).transactions[0].id
    await database.run(lambda connection: transactions_store.save_deleted(connection, user.id, every["Uber Eats"], True))
    asked = [every["Netflix"], theirs, every["Uber Eats"], every["Whole Foods"], every["Uber"]]

    december = TransactionQuery(months=(date(2026, 12, 1),))
    rows = await database.run(lambda connection: transactions_store.list_by_ids(connection, user.id, december, asked))

    assert [row.merchant_name for row in rows] == ["Netflix", "Whole Foods"]


async def test_when_rows_are_loaded_by_id_under_a_search_then_the_ones_the_letters_found_are_left_out(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *SHOP)
    every = {t.merchant_name or t.name: t.id for t in (await page_of(database, user, TransactionQuery(page_size=50))).transactions}

    rows = await load_by_ids(database, user, TransactionQuery(search="uber"), [every["Uber"], every["Uber Eats"], every["Netflix"], every["PAYROLL ACME"]])

    assert [row.merchant_name or row.name for row in rows] == ["Netflix", "PAYROLL ACME"]


PAYWEEKS = [
    ("UBER 063015", "Uber", "-5.40", date(2026, 11, 30)),
    ("NETFLIX.COM", "Netflix", "-15.49", date(2026, 12, 2)),
    ("PAYROLL ACME", None, "1240.00", date(2026, 12, 5)),
    ("ZELLE TO KOFI", None, "-200.00", date(2026, 12, 8)),
    ("PAYROLL ACME", None, "1240.00", date(2026, 12, 12)),
]


async def test_when_a_week_is_picked_then_only_its_rows_show(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, *PAYWEEKS)

    page = await page_of(database, user, TransactionQuery(months=(DEC,), week=week_span(date(2026, 12, 7))))

    assert names(page) == {"ZELLE TO KOFI", "PAYROLL ACME"} and page.total == 2


async def test_when_a_month_is_added_up_by_week_then_each_week_has_its_money_in_and_out_under_the_filters(database, new_user):
    user, stranger = await new_user(), await new_user()
    await a_bank_with(database, user, *PAYWEEKS)
    await a_bank_with(database, stranger, ("PAYROLL OTHER", None, "999.00", date(2026, 12, 3)))

    every = await load_week_totals(database, user, TransactionQuery(months=(DEC,)), DEC)
    out_only = await load_week_totals(database, user, TransactionQuery(months=(DEC,), direction=Direction.OUT), DEC)

    assert [(t.week.start.day, t.money_in, t.money_out, t.count) for t in every[:3]] == [
        (1, Decimal("1240.00"), Decimal("-15.49"), 2),
        (7, Decimal("1240.00"), Decimal("-200.00"), 2),
        (14, Decimal("0.00"), Decimal("0.00"), 0),
    ]
    assert [(t.money_in, t.money_out) for t in out_only[:2]] == [(Decimal("0.00"), Decimal("-15.49")), (Decimal("0.00"), Decimal("-200.00"))]


async def test_when_a_category_is_added_up_by_day_then_each_day_sums_its_settled_rows(database, new_user):
    user = await new_user()
    category_id = await eating_out(database, user)

    by_day = await database.run(lambda connection: transactions_store.category_by_day(connection, user.id, category_id, DEC))

    assert by_day == [DayTotal(date(2026, 12, 3), Decimal("-12.00"), 1), DayTotal(date(2026, 12, 4), Decimal("-30.00"), 1), DayTotal(date(2026, 12, 6), Decimal("-4.00"), 1)]
