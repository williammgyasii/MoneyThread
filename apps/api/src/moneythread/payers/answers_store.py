from uuid import UUID

from sqlalchemy import Connection, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from moneythread.platform.tables import payer_answers


def list_for_user(connection: Connection, user_id: UUID) -> dict[str, bool]:
    """His answers by payer key: True when he said the names are the same payer."""
    statement = select(payer_answers.c.payer_key, payer_answers.c.same).where(payer_answers.c.user_id == user_id)
    return {row.payer_key: row.same for row in connection.execute(statement)}


def save(connection: Connection, user_id: UUID, payer_key: str, same: bool) -> None:
    statement = insert(payer_answers).values(user_id=user_id, payer_key=payer_key, same=same)
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[payer_answers.c.user_id, payer_answers.c.payer_key],
            set_={"same": statement.excluded.same, "answered_at": func.now()},
        )
    )


def remove(connection: Connection, user_id: UUID, payer_key: str) -> bool:
    statement = delete(payer_answers).where(payer_answers.c.user_id == user_id, payer_answers.c.payer_key == payer_key)
    return connection.execute(statement).rowcount == 1
