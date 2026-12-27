"""Gives every row and stream saved before migration 0016 its payer key, as each sync does from 0016 on.
Run once per environment after the migration; running it again writes nothing.

Dry run (default) writes inside a transaction it rolls back and prints how many it would write. --apply commits.
Prints counts only.

Usage: DATABASE_URL=… PYTHONPATH=src uv run python scripts/fill_payer_keys.py [--apply]
"""

import argparse
import os

from moneythread.payers.payers_store import fill_missing_keys
from moneythread.platform.database import engine_from_url


def main(apply: bool) -> None:
    engine = engine_from_url(os.environ["DATABASE_URL"], ssl=True)
    with engine.connect() as connection:
        transaction = connection.begin()
        rows, streams = fill_missing_keys(connection)
        transaction.commit() if apply else transaction.rollback()
    print(f"{rows} rows and {streams} streams {'keyed' if apply else 'would be keyed'}")
    if not apply:
        print("Dry run: nothing written. Run again with --apply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gives every row and stream saved before migration 0016 its payer key.")
    parser.add_argument("--apply", action="store_true")
    main(parser.parse_args().apply)
