"""Los endpoints de las descargas programadas (D113)."""

import pytest
from sqlalchemy import select

from app.models import ReportDownload, Role

pytestmark = pytest.mark.db

REPORT = {"name": "Clientes", "screen": "report",
          "params": {"agrupar": "customer", "columnas": "net_sales"}}


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


def url(company, path=""):
    return f"/companies/{company.id}/report-downloads{path}"


def saved(client, company):
    response = client.post(f"/companies/{company.id}/saved-views", json=REPORT)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_it_is_scheduled_listed_and_cancelled_with_its_entries(client, company, dev_user):
    view = saved(client, company)
    response = client.put(url(company, f"/{view}"), json={"frequency": "weekly"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["available"] is True and data["email"] == dev_user.email and data["max"] == 10
    assert data["items"] == [{"view_id": view, "frequency": "weekly", "has_customers": True}]

    assert client.delete(url(company, f"/{view}")).json()["items"] == []
    entries = client.get(f"/companies/{company.id}/activity").json()["items"]
    assert [(e["action"], e["target"]) for e in entries][:2] == [
        ("download.cancelled", "Clientes"), ("download.scheduled", "Clientes")]


def test_without_mail_it_says_why(client, company, no_mail):
    view = saved(client, company)
    data = client.get(url(company)).json()
    assert data["available"] is False and "no envía correos" in data["reason"]
    assert client.put(url(company, f"/{view}"), json={"frequency": "weekly"}).status_code == 503


def test_the_link_of_the_mail_stops_it_without_signing_in(client, db, company):
    view = saved(client, company)
    client.put(url(company, f"/{view}"), json={"frequency": "monthly"})
    token = db.scalar(select(ReportDownload.token))
    client.cookies.clear()

    info = client.post("/report-unsubscribe/info", json={"token": token})
    assert info.json() == {"company": company.name, "frequency": "monthly", "report": "Clientes"}
    assert client.post("/report-unsubscribe", json={"token": token}).status_code == 204
    assert db.scalars(select(ReportDownload)).all() == []
