from sqlalchemy import select
from app.models import ShortLink


def test_endpoint_commit_is_rolled_back(client, test_engine):
    
    destination = "https://workxshahil.in"
    
    response  =client.post(
        "/api/v1/links",
        json={"original_url": destination},
    )
    
    assert response.status_code == 201
    
    link_id = response.json()["id"]
    
    with test_engine.connect() as connection:
        stored_id = connection.scalar(
            select(ShortLink).where(ShortLink.id == link_id)
        )
    
    assert stored_id == None
