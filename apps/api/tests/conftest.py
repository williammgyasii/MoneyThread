import sys

# The local Worker reloads on any change under src/, killing requests in flight; .pyc files
# written there by a test run would count as changes.
sys.dont_write_bytecode = True

import datetime as dt  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import uuid  # noqa: E402

from alembic import command
from alembic.config import Config
import httpx  # noqa: E402
import pytest
from sqlalchemy import text

from moneythread.platform import users_store
from moneythread.platform.database import Database, engine_from_url

NEON_API = "https://console.neon.tech/api/v2"
TEST_BRANCH_LIFETIME = dt.timedelta(hours=2)
API_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def neon_branch_url():
    """A Neon branch with the main branch's schema and none of its rows, deleted after the run.

    Schema-only branches are root branches, and the Free plan allows three with main among them, so a
    run cancelled before its teardown would hold a slot for good; the expiry hands it back."""
    api_key = os.environ.get("NEON_API_KEY")
    project_id = os.environ.get("NEON_PROJECT_ID")
    if not api_key or not project_id:
        pytest.skip("NEON_API_KEY and NEON_PROJECT_ID are needed for tests against Neon")

    neon = httpx.Client(base_url=NEON_API, headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
    expires_at = dt.datetime.now(dt.UTC) + TEST_BRANCH_LIFETIME
    created = neon.post(
        f"/projects/{project_id}/branches",
        json={
            "branch": {
                "name": f"test-{uuid.uuid4().hex[:8]}",
                "init_source": "schema-only",
                "expires_at": expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            "endpoints": [{"type": "read_write"}],
        },
    )
    if created.is_error:
        pytest.fail(f"Neon refused a test branch ({created.status_code}): {created.text}")
    body = created.json()
    try:
        yield body["connection_uris"][0]["connection_uri"]
    finally:
        neon.delete(f"/projects/{project_id}/branches/{body['branch']['id']}").raise_for_status()
        neon.close()


@pytest.fixture(scope="session")
def migrated_database_url(neon_branch_url):
    """The throwaway branch, emptied, with every Alembic migration applied from the first."""
    # A schema-only branch copies main's tables but not its alembic_version row, so the
    # migrations would collide with tables production already has.
    engine = engine_from_url(neon_branch_url, ssl=True)
    with engine.begin() as connection:
        connection.execute(text("drop schema public cascade"))
        connection.execute(text("create schema public"))
    engine.dispose()

    config = Config(str(API_ROOT / "alembic.ini"))
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = neon_branch_url
    try:
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL")
        else:
            os.environ["DATABASE_URL"] = previous
    return neon_branch_url


@pytest.fixture
def database(migrated_database_url):
    return Database.from_url(migrated_database_url, ssl=True)


@pytest.fixture
def new_user(database):
    """A user of their own, so tests sharing the branch never see each other's rows."""
    async def create():
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        return await database.run(lambda connection: users_store.get_or_create(connection, email))

    return create
