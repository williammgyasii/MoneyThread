from decimal import Decimal

import pytest

from moneythread.categories import categories_store
from moneythread.categories.models import StarterCategory
from scripts.split_rent_and_giving import split
from tests.builders import cipher, ids, link, page, transactions_of
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

OLD_LIST = (
    StarterCategory("expense", "Rent and utilities", "#ca8a04", "house", ("RENT_AND_UTILITIES", "HOME_IMPROVEMENT")),
    StarterCategory("expense", "Family support", "#db2777", "gift", ("GOVERNMENT_AND_NON_PROFIT_DONATIONS",)),
    StarterCategory("expense", "Other", "#a8a29e", "circle", ("OTHER",)),
)


def row(code: str, detailed: str) -> dict:
    return plaid_transaction(ids()[2], personal_finance_category={"primary": code, "detailed": detailed})


async def a_reader_on_the_old_list(database, new_user):
    """Rent and utilities as one category with an $800 budget, and giving filed with family, as before the split."""
    user = await new_user()
    await database.run(lambda connection: categories_store.add_starter(connection, user.id, OLD_LIST))
    old = await named(database, user, "Rent and utilities")
    await database.run(lambda connection: categories_store.set_monthly_budget(connection, old.id, Decimal("800.00")))
    item_id, account_id, _ = ids()
    rows = [
        row("RENT_AND_UTILITIES", "RENT_AND_UTILITIES_RENT"),
        row("RENT_AND_UTILITIES", "RENT_AND_UTILITIES_GAS_AND_ELECTRICITY"),
        row("HOME_IMPROVEMENT", "HOME_IMPROVEMENT_FURNITURE"),
        row("GOVERNMENT_AND_NON_PROFIT", "GOVERNMENT_AND_NON_PROFIT_DONATIONS"),
    ]
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(added=[{**r, "account_id": account_id} for r in rows], accounts=[plaid_account(account_id)])])
    await link(plaid, cipher(), database, user)
    return user, old


async def named(database, user, name):
    listed = await database.run(lambda connection: categories_store.list_categories(connection, user.id))
    return next(category for category in listed if category.name == name)


async def filed_by_code(database, user):
    names = {category.id: category.name for category in await database.run(lambda connection: categories_store.list_categories(connection, user.id))}
    return {r.category_detailed: names[r.filed.id] for r in await transactions_of(database, user)}


async def test_when_the_old_list_is_split_then_rent_keeps_its_budget_and_bills_and_giving_get_their_own(database, new_user):
    user, old = await a_reader_on_the_old_list(database, new_user)

    await database.run(lambda connection: split(connection, user.id))

    rent = await named(database, user, "Rent")
    assert (rent.id, rent.monthly_budget) == (old.id, Decimal("800.00"))
    expenses = [c.name for c in await database.run(lambda connection: categories_store.list_categories(connection, user.id)) if c.type == "expense"]
    assert expenses == ["Rent", "Utilities", "Family support", "Church", "Tithe", "Other"]
    assert await filed_by_code(database, user) == {
        "RENT_AND_UTILITIES_RENT": "Rent",
        "RENT_AND_UTILITIES_GAS_AND_ELECTRICITY": "Utilities",
        "HOME_IMPROVEMENT_FURNITURE": "Utilities",
        "GOVERNMENT_AND_NON_PROFIT_DONATIONS": "Church",
    }


async def test_when_the_split_runs_again_then_nothing_changes(database, new_user):
    user, _ = await a_reader_on_the_old_list(database, new_user)
    await database.run(lambda connection: split(connection, user.id))
    before = await database.run(lambda connection: (categories_store.list_categories(connection, user.id), categories_store.plaid_map(connection, user.id)))

    changed = await database.run(lambda connection: split(connection, user.id))

    after = await database.run(lambda connection: (categories_store.list_categories(connection, user.id), categories_store.plaid_map(connection, user.id)))
    assert (changed, after) == (False, before)


async def test_when_a_reader_has_no_rent_and_utilities_then_the_split_leaves_them_alone(database, new_user):
    user = await new_user()
    await database.run(lambda connection: categories_store.add_starter(connection, user.id, OLD_LIST[1:]))
    before = await database.run(lambda connection: categories_store.list_categories(connection, user.id))

    changed = await database.run(lambda connection: split(connection, user.id))

    assert (changed, await database.run(lambda connection: categories_store.list_categories(connection, user.id))) == (False, before)
