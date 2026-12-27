"""Apuntarse al informe por correo y dejar de recibirlo (mejora 25, D90)."""

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import ReportSubscription, Role

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company("Tienda Sol")
    join(dev_user, company, Role.READER)
    return company


def _url(company) -> str:
    return f"/companies/{company.id}/report-subscription"


def test_any_member_signs_up_changes_and_leaves(client, company, dev_user):
    assert client.get(_url(company)).json() == {
        "available": True, "frequency": None, "email": dev_user.email}

    assert client.put(_url(company), json={"frequency": "weekly"}).json()["frequency"] == "weekly"
    assert client.put(_url(company), json={"frequency": "monthly"}).json()["frequency"] == "monthly"
    assert client.put(_url(company), json={"frequency": None}).json()["frequency"] is None


def test_without_mail_it_is_not_offered(client, company, no_mail):
    assert client.get(_url(company)).json()["available"] is False
    assert client.put(_url(company), json={"frequency": "weekly"}).status_code == 503


def test_the_shared_account_cannot_sign_up(client, company, dev_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", dev_user.email)
    assert client.get(_url(company)).json()["available"] is False
    assert client.put(_url(company), json={"frequency": "weekly"}).status_code == 403


def test_the_link_of_the_mail_works_without_signing_in_and_asks_before_leaving(client, db, company):
    client.put(_url(company), json={"frequency": "weekly"})
    token = db.scalar(select(ReportSubscription.token))
    client.cookies.clear()

    # Abrirlo (preguntar qué es) no cambia nada.
    info = client.post("/report-unsubscribe/info", json={"token": token})
    assert info.json() == {"company": "Tienda Sol", "frequency": "weekly"}
    assert db.scalar(select(ReportSubscription.token)) == token

    assert client.post("/report-unsubscribe", json={"token": token}).status_code == 204
    assert db.scalar(select(ReportSubscription)) is None
    again = client.post("/report-unsubscribe", json={"token": token})
    assert again.status_code == 404 and "ya no vale" in again.json()["detail"]
