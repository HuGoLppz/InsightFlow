"""Borrar una empresa (D61) y la propia cuenta (D62) por la API."""

import pytest

from app.api.deps import SESSION_COOKIE
from app.models import Role

from .conftest import DEV_PASSWORD

pytestmark = pytest.mark.db


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    return company


def close(client, company, password=DEV_PASSWORD, name="Tienda"):
    return client.post(f"/companies/{company.id}/deletion", json={"password": password, "name": name})


def test_the_owner_deletes_sees_it_pending_and_cancels(client, company):
    response = close(client, company)

    assert response.status_code == 202, response.text
    assert client.get("/companies").json() == []
    assert client.get(f"/companies/{company.id}").status_code == 404
    [pending] = client.get("/company-deletions").json()
    assert pending == response.json()
    assert (pending["company_id"], pending["name"]) == (str(company.id), "Tienda")

    assert client.delete(f"/company-deletions/{company.id}").status_code == 204
    assert [c["name"] for c in client.get("/companies").json()] == ["Tienda"]


@pytest.mark.parametrize("wrong", [{"password": "no-es-la-suya"}, {"name": "Otra"}])
def test_a_wrong_password_or_name_is_a_bad_request(client, company, wrong):
    response = close(client, company, **wrong)

    # No es un 401: la sesión sigue abierta.
    assert response.status_code == 400
    assert client.get(f"/companies/{company.id}").status_code == 200


def test_wrong_passwords_to_delete_a_company_also_end_in_a_wait(client, company):
    url = f"/companies/{company.id}/deletion"
    for _ in range(5):
        assert client.post(url, json={"password": "mal", "name": company.name}).status_code == 400

    response = client.post(url, json={"password": DEV_PASSWORD, "name": company.name})

    assert response.status_code == 400
    assert "espera 15 minutos" in response.json()["detail"]
    assert client.get(f"/companies/{company.id}/profiles").status_code == 200


def test_only_the_owner_can_delete_it(client, dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.ADMIN)

    assert close(client, company).status_code == 403
    assert "delete_company" not in client.get(f"/companies/{company.id}").json()["permissions"]


def test_cancelling_a_company_of_others_is_not_found(client, dev_user, make_company):
    assert client.delete(f"/company-deletions/{make_company('Ajena').id}").status_code == 404


def test_deleting_the_account_closes_the_session(client, dev_user):
    response = client.post("/auth/account/delete", json={"password": DEV_PASSWORD})

    assert response.status_code == 204, response.text
    assert SESSION_COOKIE not in client.cookies
    login = client.post("/auth/login", json={"email": "dev@insightflow.local", "password": DEV_PASSWORD})
    assert login.status_code == 401


def test_the_account_stays_with_a_wrong_password_or_as_last_owner(client, company):
    assert client.post("/auth/account/delete", json={"password": "no-es"}).status_code == 400
    last_owner = client.post("/auth/account/delete", json={"password": DEV_PASSWORD})
    assert last_owner.status_code == 409
    assert "Tienda" in last_owner.json()["detail"]
    assert client.get("/auth/me").status_code == 200
