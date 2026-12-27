from sqlalchemy import Connection

from moneythread.payers import answers_store, payers_store
from moneythread.payers.models import PayerAnswer, Suggestion
from moneythread.platform.database import Database
from moneythread.platform.models import User


async def load_suggestions(database: Database, user: User) -> list[Suggestion]:
    """The payers to ask him about: two or more names on his money in, and no answer yet."""

    def read(connection: Connection) -> list[Suggestion]:
        answered = answers_store.list_for_user(connection, user.id)
        names = payers_store.names_by_key(connection, user.id)
        return [Suggestion(key, key_names) for key, key_names in names.items() if key not in answered]

    return await database.run(read)


async def load_answers(database: Database, user: User) -> list[PayerAnswer]:
    """What he said about each payer he was asked about, with the names it covers; a payer whose rows are gone is left
    out."""

    def read(connection: Connection) -> list[PayerAnswer]:
        answered = answers_store.list_for_user(connection, user.id)
        names = payers_store.names_by_key(connection, user.id)
        return [PayerAnswer(key, key_names, answered[key]) for key, key_names in names.items() if key in answered]

    return await database.run(read)


async def answer(database: Database, user: User, payer_key: str, same: bool) -> bool:
    """False when the payer isn't one he could be asked about."""

    def write(connection: Connection) -> bool:
        if payer_key not in payers_store.names_by_key(connection, user.id):
            return False
        answers_store.save(connection, user.id, payer_key, same)
        return True

    return await database.run(write)


async def forget(database: Database, user: User, payer_key: str) -> bool:
    """Takes back his answer, so the names show as before and he is asked again; False when he gave none."""
    return await database.run(lambda connection: answers_store.remove(connection, user.id, payer_key))
