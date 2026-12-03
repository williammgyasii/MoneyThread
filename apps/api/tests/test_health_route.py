from fastapi.testclient import TestClient

from moneythread.app import create_app
from moneythread.routes.health import get_database


class ReachableDatabase:
    async def ping(self) -> None:
        return None


class UnreachableDatabase:
    async def ping(self) -> None:
        raise ConnectionError("connection refused")


def client_with(database) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_database] = lambda: database
    return TestClient(app)


def test_when_the_database_answers_then_get_health_returns_200_and_up():
    response = client_with(ReachableDatabase()).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "database": "up"}


def test_when_the_database_fails_then_get_health_returns_503_and_down():
    response = client_with(UnreachableDatabase()).get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"ok": False, "database": "down"}
