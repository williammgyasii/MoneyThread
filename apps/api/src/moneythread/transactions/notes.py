from uuid import UUID

from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store

MAX_NOTE_LENGTH = 500


def cleaned(note: str) -> str | None:
    """The note as kept: without surrounding spaces, and None when nothing is left. Too long is a ValueError."""
    kept = note.strip()
    if len(kept) > MAX_NOTE_LENGTH:
        raise ValueError(f"A note holds up to {MAX_NOTE_LENGTH} characters.")
    return kept or None


async def save_note(database: Database, user: User, transaction_id: UUID, note: str) -> bool:
    """False when the row isn't his."""
    kept = cleaned(note)
    return await database.run(lambda connection: transactions_store.save_note(connection, user.id, transaction_id, kept))


async def save_deleted(database: Database, user: User, transaction_id: UUID, deleted: bool) -> bool:
    """Deletes or restores one of his rows; False when it isn't his."""
    return await database.run(lambda connection: transactions_store.save_deleted(connection, user.id, transaction_id, deleted))
