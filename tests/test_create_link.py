from sqlalchemy import select, func
from app.models import ShortLink


def test_create_short_link(client ,test_connection):
    destination = "https://workxshahil.in"
    expected_url = "https://workxshahil.in/"
    
    response = client.post(
        "/api/v1/links",
        json={"original_url" : destination}
    )


    assert response.status_code == 201, response.text
    
    data = response.json()
    
    
      # Verify the API response.
    
    assert isinstance(data["id"], int)
    assert data["id"] > 0
    assert data["original_url"] == expected_url
    
    assert len(data["short_code"]) == 7
    assert data["short_code"].isascii()
    assert data["short_code"].isalnum()
    
    assert data["short_url"] == (
        f"http://testserver/{data["short_code"]}"
    )
    
    statment = select(
        ShortLink.original_url,
        ShortLink.short_code
    ).where(
        ShortLink.id == data["id"]
    )
    
    sorted_link = test_connection.execute(statment).one()
    
    assert sorted_link.original_url == expected_url
    assert sorted_link.short_code == data["short_code"]
    
    
def test_create_short_link_with_invalid_url(client,test_connection):
    
    count_statment = select(func.count()).select_from(ShortLink)
    
    count_before = test_connection.execute(count_statment).scalar_one()
    
    response = client.post(
        "/api/v1/links",
        json={"original_url": "not-a-valid-url"}
    )
    
    assert response.status_code == 422, response.text
    
    errors = response.json()["detail"]
    
    assert any(
        error["loc"] == ["body", "original_url"]
        for error in errors
    )
    
    count_after = test_connection.execute(count_statment).scalar_one()
    
    assert count_before == count_after
    
    

def test_create_short_link_requires_original_url(client, test_connection):
    count_statment = select(func.count()).select_from(ShortLink)
    
    count_before = test_connection.execute(count_statment).scalar_one()
    
    response = client.post(
        "/api/v1/links",
        json={}
    )
    
    assert response.status_code == 422, response.text
    
    errors = response.json()["detail"]
    
    assert any(
        error["loc"] ==  ["body", "original_url"]
        and error["type"] == "missing"
        for error in errors
    )
    
    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_before == count_after