import pytest

from moneythread.platform.database import Database


@pytest.mark.neon
@pytest.mark.anyio
async def test_when_connected_to_a_real_neon_branch_then_ping_succeeds(neon_branch_url):
    await Database.from_url(neon_branch_url, ssl=True).ping()


@pytest.mark.anyio
async def test_when_the_host_does_not_exist_then_ping_raises():
    database = Database.from_url("postgresql://nobody:nothing@nonexistent.invalid:5432/none", ssl=False)

    with pytest.raises(Exception):
        await database.ping()
