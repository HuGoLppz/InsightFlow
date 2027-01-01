"""Apuntarse a los avisos por correo y dejarlos (D144)."""

import pytest
from sqlalchemy import select

from app.models import AlertSubscription, Role

pytestmark = pytest.mark.db


@pytest.fixture
def url(dev_user, make_company, join):
    company = make_company("Tienda Sol")
    join(dev_user, company, Role.READER)
    return f"/companies/{company.id}/alert-subscription"


def test_any_member_signs_up_and_leaves(client, url, dev_user):
    assert client.get(url).json() == {"available": True, "subscribed": False, "email": dev_user.email}
    assert client.put(url, json={"subscribed": True}).json()["subscribed"] is True
    assert client.put(url, json={"subscribed": True}).json()["subscribed"] is True
    assert client.put(url, json={"subscribed": False}).json()["subscribed"] is False


def test_without_mail_it_is_not_offered(client, url, no_mail):
    assert client.get(url).json()["available"] is False
    assert client.put(url, json={"subscribed": True}).status_code == 503


def test_the_link_of_the_mail_works_without_signing_in(client, db, url):
    client.put(url, json={"subscribed": True})
    token = db.scalar(select(AlertSubscription.token))
    client.cookies.clear()
    info = client.post("/report-unsubscribe/info", json={"token": token})
    assert info.json() == {"company": "Tienda Sol", "alerts": True}
    assert client.post("/report-unsubscribe", json={"token": token}).status_code == 204
    assert client.post("/report-unsubscribe", json={"token": token}).status_code == 404
