import pytest

from moneythread.services.health import HealthReport, check_health


class ReachableDatabase:
    async def ping(self) -> None:
        return None


class UnreachableDatabase:
    async def ping(self) -> None:
        raise ConnectionError("connection refused")


@pytest.mark.anyio
async def test_when_the_database_answers_then_health_is_ok_and_database_up():
    assert await check_health(ReachableDatabase()) == HealthReport(ok=True, database="up")


@pytest.mark.anyio
async def test_when_the_database_fails_then_health_is_not_ok_and_database_down():
    assert await check_health(UnreachableDatabase()) == HealthReport(ok=False, database="down")
