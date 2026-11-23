
import json
from sqlalchemy import func, select
from app.models import ClickEvents


def test_analytic_endpoint(client, test_connection):
    destination = "http://workxshahil.in"
    main_destination = "http://workxshahil.in/"

    response = client.post(
        "/api/v1/links",
        json={"original_url": destination}
    )

    assert response.status_code == 201, response.text

    data = response.json()

    link_id = data["id"]

    analytics_response = client.get(f"/api/v1/links/{link_id}/analytics")

    assert analytics_response.status_code == 200, analytics_response.text

    analytics = analytics_response.json()

    assert analytics["total_clicks"] == 0
    assert analytics["short_code"] == data["short_code"]
    assert analytics["original_url"] == main_destination

    statement = select(func.count()).select_from(ClickEvents).where(ClickEvents.short_link_id == link_id)

    redirect_response = test_connection.execute(statement).scalar() or 0

    assert redirect_response == 0, "Click events should be 0 before redirect"




def test_analytics_endpoint_with_redirect(client, test_connection):
    destination = "http://workxshahil.in"
    expected_destination = "http://workxshahil.in/"

    response  = client.post(
         "/api/v1/links",
         json={"original_url": destination}
    )


    assert response.status_code == 201, response.text

    data = response.json()


    visit_shortcode_response = client.get(
        f"/{data["short_code"]}",
        follow_redirects=False
    ) 

    assert visit_shortcode_response.status_code == 302, visit_shortcode_response.text

    fetch_analytic = client.get(
        f"/api/v1/links/{data["id"]}/analytics"
    )

    assert fetch_analytic.status_code == 200, fetch_analytic.text

    analytics = fetch_analytic.json()

    assert analytics["total_clicks"] == 1

    second_visit_shortcode_response = client.get(
        f"/{data["short_code"]}",
        follow_redirects=False
    ) 
    assert second_visit_shortcode_response.status_code == 302, second_visit_shortcode_response.text

    second_fetch_analytics = client.get(
        f"/api/v1/links/{data["id"]}/analytics"
    )
    
    assert second_fetch_analytics.status_code == 200, second_fetch_analytics.text

    new_analytic = second_fetch_analytics.json()

    assert new_analytic["total_clicks"] == 2
