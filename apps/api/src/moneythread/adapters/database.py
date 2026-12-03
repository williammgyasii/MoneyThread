import ssl as tls

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.pool import NullPool

from moneythread.adapters.polling_lock import PollingLock

# Python Workers run synchronous drivers over async sockets; Cloudflare asks that
# synchronous database calls be serialized.
_database_lock = PollingLock()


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
        parsed = make_url(url).set(drivername="postgresql+pg8000").difference_update_query(["sslmode", "channel_binding"])
        connect_args = {"ssl_context": tls.create_default_context()} if ssl else {}
        return cls(create_engine(parsed, poolclass=NullPool, connect_args=connect_args))

    async def ping(self) -> None:
        async with _database_lock.hold():
            with self._engine.connect() as connection:
                connection.execute(text("select 1"))
