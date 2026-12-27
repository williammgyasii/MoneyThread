import datetime as dt
from uuid import UUID

from sqlalchemy import Connection
from sqlalchemy.dialects.postgresql import insert

from moneythread.platform.tables import coin_questions


def count_question(connection: Connection, user_id: UUID, day: dt.date, limit: int) -> bool:
    """Counts one question toward his day; False, counting nothing, once the day has `limit`. One statement: the
    database locks the day's row while it checks, so questions sent together can't pass the limit."""
    statement = insert(coin_questions).values(user_id=user_id, day=day, asked=1)
    counted = connection.execute(
        statement.on_conflict_do_update(
            index_elements=[coin_questions.c.user_id, coin_questions.c.day],
            set_={"asked": coin_questions.c.asked + 1},
            where=coin_questions.c.asked < limit,
        ).returning(coin_questions.c.asked)
    )
    return counted.scalar_one_or_none() is not None
