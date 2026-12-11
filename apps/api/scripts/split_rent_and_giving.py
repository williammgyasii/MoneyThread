"""Splits each reader's Rent and utilities into Rent and Utilities, and gives giving its own Church and Tithe.
Rent keeps the old category (its id, colour, budget and rules); Plaid's bill and donation codes move to the new ones,
then the rows are filed again. A reader without Rent and utilities is left alone; running it again moves nothing.

Dry run (default) splits inside a transaction it rolls back and prints counts. --apply commits.

Usage: DATABASE_URL=… PYTHONPATH=src uv run python scripts/split_rent_and_giving.py [--apply]
"""

import argparse
import os
from uuid import UUID

from sqlalchemy import Connection, select
from sqlalchemy.dialects.postgresql import insert

from moneythread.categories import categories_store
from moneythread.categories.refiling import refile
from moneythread.categories.starter import STARTER
from moneythread.platform.database import engine_from_url
from moneythread.platform.tables import plaid_category_map, users

OLD_NAME = "Rent and utilities"
DONATIONS = "GOVERNMENT_AND_NON_PROFIT_DONATIONS"


def split(connection: Connection, user_id: UUID) -> bool:
    """True when the reader had Rent and utilities and it was split."""
    listed = {category.name: category for category in categories_store.list_categories(connection, user_id)}
    old = listed.get(OLD_NAME)
    if old is None or "Rent" in listed:
        return False
    categories_store.change_category(connection, old.id, {"name": "Rent"})
    plaid_map = categories_store.plaid_map(connection, user_id)
    giving = plaid_map.get(DONATIONS)
    utilities = _add_after(connection, user_id, "Utilities", old.id)
    church = _add_after(connection, user_id, "Church", giving or utilities)
    _add_after(connection, user_id, "Tithe", church)
    _point(connection, user_id, {"RENT_AND_UTILITIES": utilities, "HOME_IMPROVEMENT": utilities, "RENT_AND_UTILITIES_RENT": old.id, DONATIONS: church})
    refile(connection, user_id)
    return True


def _add_after(connection: Connection, user_id: UUID, name: str, after: UUID) -> UUID:
    """A category of that name the reader already made is kept where it is."""
    mine = next((category.id for category in categories_store.list_categories(connection, user_id) if category.name == name), None)
    if mine is not None:
        return mine
    look = next(category for category in STARTER if category.name == name)
    added = categories_store.add_category(connection, user_id, type=look.type, name=name, color=look.color, icon=look.icon)
    order = [category.id for category in categories_store.list_categories(connection, user_id) if category.type == look.type and category.id != added]
    categories_store.put_category_at(connection, user_id, added, order.index(after) + 1)
    return added


def _point(connection: Connection, user_id: UUID, codes: dict[str, UUID]) -> None:
    for code, category_id in codes.items():
        connection.execute(
            insert(plaid_category_map)
            .values(user_id=user_id, plaid_code=code, category_id=category_id)
            .on_conflict_do_update(index_elements=["user_id", "plaid_code"], set_={"category_id": category_id})
        )


def main(apply: bool) -> None:
    engine = engine_from_url(os.environ["DATABASE_URL"], ssl=True)
    with engine.connect() as connection:
        user_ids = list(connection.execute(select(users.c.id)).scalars())
    done = 0
    for user_id in user_ids:
        with engine.connect() as connection:
            transaction = connection.begin()
            done += split(connection, user_id)
            transaction.commit() if apply else transaction.rollback()
    print(f"{len(user_ids)} users, {done} {'split' if apply else 'would be split'}")
    if not apply:
        print("Dry run: nothing written. Run again with --apply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Split Rent and utilities; add Church and Tithe.")
    parser.add_argument("--apply", action="store_true")
    main(parser.parse_args().apply)
