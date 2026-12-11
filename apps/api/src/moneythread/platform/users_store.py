import datetime as dt
from uuid import UUID

from sqlalchemy import Connection, select
from sqlalchemy.dialects.postgresql import insert

from moneythread.platform.models import User
from moneythread.platform.tables import users


def get_or_create(connection: Connection, email: str) -> User:
    statement = (
        insert(users)
        .values(email=email)
        .on_conflict_do_update(index_elements=[users.c.email], set_={"email": email})
        .returning(users.c.id, users.c.email)
    )
    row = connection.execute(statement).one()
    return User(id=row.id, email=row.email)


def history_starts_on(connection: Connection, user_id: UUID) -> dt.date | None:
    """The first posted day of transactions the user keeps; None keeps everything."""
    return connection.execute(select(users.c.history_starts_on).where(users.c.id == user_id)).scalar_one()
