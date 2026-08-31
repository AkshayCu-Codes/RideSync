from typing import Self

from fastapi.testclient import TestClient

from app.db.session import check_database_connection, get_database_engine
from app.main import app


class FakeConnection:
    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def execute(self, statement: object) -> None:
        assert str(statement) == "SELECT 1"


class HealthyDatabaseEngine:
    def connect(self) -> FakeConnection:
        return FakeConnection()


def test_database_connection_runs_readiness_query() -> None:
    check_database_connection(HealthyDatabaseEngine())  # type: ignore[arg-type]


def test_database_health_endpoint_returns_healthy_for_available_database() -> None:
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_database_engine] = HealthyDatabaseEngine

    try:
        with TestClient(app) as client:
            response = client.get("/health/database")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
