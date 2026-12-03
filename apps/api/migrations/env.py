import os

from alembic import context

from moneythread.adapters.database import engine_from_url
from moneythread.adapters.tables import metadata

# Migrations run from a laptop or CI, never from the Worker: DATABASE_URL is a direct Neon URL.
engine = engine_from_url(os.environ["DATABASE_URL"], ssl=True)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
