from sqlalchemy import Connection
from sqlalchemy.dialects.postgresql import insert

from moneythread.adapters.tables import users
from moneythread.domain import User


def get_or_create(connection: Connection, email: str) -> User:
    statement = (
        insert(users)
        .values(email=email)
        .on_conflict_do_update(index_elements=[users.c.email], set_={"email": email})
        .returning(users.c.id, users.c.email)
    )
    row = connection.execute(statement).one()
    return User(id=row.id, email=row.email)
