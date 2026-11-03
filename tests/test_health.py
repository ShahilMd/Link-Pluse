from fastapi import status
from conftest import client



def test_health_check(client):
    result = client.get("/health")

    assert result.status_code == status.HTTP_200_OK
    assert result.json() == {"status": "OK"}


def test_health_content_type(client):

    response = client.get("/health")

    assert response.headers["content-type"] == "application/json"

