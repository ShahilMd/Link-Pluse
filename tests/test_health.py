from fastapi import status
from sqlalchemy.exc import OperationalError

from conftest import client


def test_health_check(client):
    result = client.get("/health")

    assert result.status_code == status.HTTP_200_OK
    assert result.json() == {"status": "OK"}



def test_health_content_type(client):

    response = client.get("/health")

    assert response.headers["content-type"] == "application/json"


def test_database_health_uses_the_injected_session(client):
    """The readiness check must run through get_db so it can be isolated."""
    response = client.get("/health/db")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"database": "connected"}


def test_database_health_reports_a_controlled_failure(monkeypatch):
    """A database outage must not surface an internal error to the caller."""
    from fastapi.testclient import TestClient

    from app.database import get_db
    from app.main import app

    class BrokenSession:
        def execute(self, statement):
            raise OperationalError("SELECT 1", {}, Exception("database down"))

        def rollback(self):
            pass

    def override_get_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/health/db")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["detail"] == "Database connection failed"
