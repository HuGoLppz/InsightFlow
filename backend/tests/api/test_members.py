"""Miembros de una empresa por la API (D45 y D46)."""

import pytest

from app.models import CompanyMembership, Role

pytestmark = pytest.mark.db


@pytest.fixture
def company(make_company):
    return make_company("Tienda")


@pytest.fixture
def member(make_user, join, company):
    def add(email: str, role: Role):
        user = make_user(email)
        join(user, company, role)
        return user
    return add


def url(company, rest: str = "") -> str:
    return f"/companies/{company.id}/members{rest}"


def test_the_owner_lists_the_members(client, dev_user, join, company, member):
    join(dev_user, company, Role.OWNER)
    ana = member("ana@example.com", Role.ANALYST)

    response = client.get(url(company))

    assert response.status_code == 200, response.text
    body = response.json()
    assert [(m["email"], m["role"]) for m in body] == [
        ("ana@example.com", "analyst"), ("dev@insightflow.local", "owner")]
    assert body[0]["user_id"] == str(ana.id)
    assert set(body[0]) == {"user_id", "email", "display_name", "role", "joined_at"}


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner_manages_members(client, dev_user, join, company, member, role):
    join(dev_user, company, role)
    ana = member("ana@example.com", Role.READER)

    responses = [client.get(url(company)),
                 client.patch(url(company, f"/{ana.id}"), json={"role": "admin"}),
                 client.delete(url(company, f"/{ana.id}"))]

    for response in responses:
        assert response.status_code == 403, response.text
        assert "gestionar los miembros" in response.json()["detail"]


def test_the_owner_changes_a_role(client, db, dev_user, join, company, member):
    join(dev_user, company, Role.OWNER)
    ana = member("ana@example.com", Role.ANALYST)

    response = client.patch(url(company, f"/{ana.id}"), json={"role": "admin"})

    assert response.status_code == 200, response.text
    assert (response.json()["email"], response.json()["role"]) == ("ana@example.com", "admin")
    db.expire_all()
    assert db.get(CompanyMembership, (company.id, ana.id)).role is Role.ADMIN


def test_an_unknown_role_is_rejected(client, dev_user, join, company, member):
    join(dev_user, company, Role.OWNER)
    ana = member("ana@example.com", Role.ANALYST)

    response = client.patch(url(company, f"/{ana.id}"), json={"role": "jefe"})

    assert response.status_code == 422


def test_the_last_owner_keeps_the_role(client, dev_user, join, company):
    join(dev_user, company, Role.OWNER)

    response = client.patch(url(company, f"/{dev_user.id}"), json={"role": "admin"})

    assert response.status_code == 409
    assert response.json()["detail"].startswith("la empresa se quedaría sin propietario")


def test_a_user_who_is_not_a_member_is_not_found(client, dev_user, join, company, make_user):
    join(dev_user, company, Role.OWNER)
    stranger = make_user("ajeno@example.com")

    patch = client.patch(url(company, f"/{stranger.id}"), json={"role": "admin"})
    delete = client.delete(url(company, f"/{stranger.id}"))

    assert (patch.status_code, delete.status_code) == (404, 404)
    assert patch.json() == {"detail": "esta persona no es miembro de la empresa"}


def test_the_owner_removes_a_member(client, db, dev_user, join, company, member):
    join(dev_user, company, Role.OWNER)
    bea = member("bea@example.com", Role.READER)

    response = client.delete(url(company, f"/{bea.id}"))

    assert response.status_code == 204
    db.expire_all()
    assert db.get(CompanyMembership, (company.id, bea.id)) is None


def test_a_member_who_leaves_loses_access_at_once(client, dev_user, join, company, member):
    join(dev_user, company, Role.READER)
    member("olga@example.com", Role.OWNER)

    response = client.delete(f"/companies/{company.id}/membership")

    assert response.status_code == 204
    # La sesión sigue abierta, pero la empresa ya no es suya.
    assert client.get(f"/companies/{company.id}").status_code == 404
    assert client.get("/companies").json() == []


def test_the_last_owner_cannot_leave(client, dev_user, join, company):
    join(dev_user, company, Role.OWNER)

    response = client.delete(f"/companies/{company.id}/membership")

    assert response.status_code == 409
    assert client.get(f"/companies/{company.id}").status_code == 200
