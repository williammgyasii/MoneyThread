import ssl as tls
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.pool import NullPool

from moneythread.adapters.polling_lock import PollingLock

# Python Workers run synchronous drivers over async sockets; Cloudflare asks that
# synchronous database calls be serialized.
_database_lock = PollingLock()

T = TypeVar("T")


def engine_from_url(url: str, *, ssl: bool) -> Engine:
    parsed = make_url(url).set(drivername="postgresql+pg8000").difference_update_query(["sslmode", "channel_binding"])
    connect_args = {"ssl_context": tls.create_default_context()} if ssl else {}
    return create_engine(parsed, poolclass=NullPool, connect_args=connect_args)


class Database:
    def __init__(self, engine: Engine):
        self._engine = engine

    @classmethod
    def from_hyperdrive(cls, hyperdrive) -> "Database":
        url = URL.create(
            "postgresql+pg8000",
            username=hyperdrive.user,
            password=hyperdrive.password,
            host=hyperdrive.host,
            port=int(hyperdrive.port),
            database=hyperdrive.database,
        )
        return cls(create_engine(url, poolclass=NullPool))

    @classmethod
    def from_url(cls, url: str, *, ssl: bool) -> "Database":
        return cls(engine_from_url(url, ssl=ssl))

    async def run(self, work: Callable[[Connection], T]) -> T:
        """Runs `work` in one transaction: committed when it returns, rolled back when it raises."""
        async with _database_lock.hold():
            with self._engine.begin() as connection:
                return work(connection)

    async def ping(self) -> None:
        await self.run(lambda connection: connection.execute(text("select 1")))
