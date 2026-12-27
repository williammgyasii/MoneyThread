"""Gives every user the starter categories and files their rows, as each sync does from migration 0008 on.
Run once per environment after the migration; running it again moves nothing.

Dry run (default) files inside a transaction it rolls back and prints how many rows would move. --apply commits.
Prints counts only.

Usage: DATABASE_URL=… PYTHONPATH=src uv run python scripts/file_categories.py [--apply]
"""

import argparse
import os

from sqlalchemy import select

from moneythread.categories.refiling import refile
from moneythread.platform.database import engine_from_url
from moneythread.platform.tables import users


def main(apply: bool) -> None:
    engine = engine_from_url(os.environ["DATABASE_URL"], ssl=True)
    with engine.connect() as connection:
        user_ids = list(connection.execute(select(users.c.id)).scalars())
    moved = 0
    for user_id in user_ids:
        with engine.connect() as connection:
            transaction = connection.begin()
            moved += refile(connection, user_id)
            transaction.commit() if apply else transaction.rollback()
    print(f"{len(user_ids)} users, {moved} rows {'filed' if apply else 'would be filed'}")
    if not apply:
        print("Dry run: nothing written. Run again with --apply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gives every user the starter categories and files their rows.")
    parser.add_argument("--apply", action="store_true")
    main(parser.parse_args().apply)
