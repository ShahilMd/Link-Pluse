from sqlalchemy import select, func

from app.models import ClickEvents, ShortLink

def test_short_link_redirects_to_original_url(client ,test_connection):
    destination = "https://vercel.com"
    expected_url = "https://vercel.com/"


    short_link = client.post(
        "/api/v1/links",
        json={"original_url": destination}
    )

    assert short_link.status_code == 201, short_link.text

    link = short_link.json() 

    redirect_response = client.get(
        f"/{link["short_code"]}",
        follow_redirects=False
    )

    assert redirect_response.status_code == 302, redirect_response.text
    assert redirect_response.headers["location"] == expected_url




def test_redirect_records_one_click(client, test_connection):
    destination = "https://google.com"

    short_Link = client.post(
        "api/v1/links",
        json={"original_url": destination}
    )

    assert short_Link.status_code == 201, short_Link.text

    generated_link_response = short_Link.json()

    count_statment = select(
        func.count()
    ).select_from(
        ClickEvents
    ).where(
        generated_link_response["id"] ==ClickEvents.short_link_id 
    )

    count_before = test_connection.execute(count_statment).scalar() or 0

    assert count_before == 0, "Click events should be 0 before redirect"

    redirect = client.get(
        f"/{generated_link_response["short_code"]}",
        follow_redirects=False
    )


    assert redirect.status_code == 302, redirect.text

    count_after = test_connection.execute(count_statment).scalar() or 0

    assert count_after == count_before + 1, "Click events should be 1 after redirect"



def test_unknown_short_code(client, test_connection):
    short_code = "fsjbfjk"

    code_exist = test_connection.execute(
        select(
            ShortLink.id
        )
        .where(
            ShortLink.short_code == short_code
        )).scalar_one_or_none()

    assert code_exist is None

    count_statment = select(
        func.count()
    ).select_from(ClickEvents)

    count_before = test_connection.execute(count_statment).scalar_one()

    result = client.get(
        f"/{short_code}",
        follow_redirects=False,
    )

    assert result.status_code == 404, result.text
    assert "location" not in result.headers
    assert result.json()["detail"] == "Short link not found"


    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_before == count_after