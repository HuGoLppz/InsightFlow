"""Empresas del usuario: listar y crear (tarea 3.2)."""

import pytest

from app.models import CompanyMembership, Role

pytestmark = pytest.mark.db


# --- Listar ------------------------------------------------------------------

def test_the_list_shows_only_the_users_companies_with_their_role(
        client, dev_user, make_company, make_user, join):
    join(dev_user, make_company("Tienda Norte"), Role.READER)
    join(dev_user, make_company("Almacén Sur"), Role.OWNER)
    other_user = make_user("otra@example.com")
    join(other_user, make_company("Empresa ajena"), Role.OWNER)

    response = client.get("/companies")

    assert response.status_code == 200
    # Ordenadas por nombre; la empresa de otro usuario no aparece.
    assert [(c["name"], c["role"]) for c in response.json()] == [
        ("Almacén Sur", "owner"), ("Tienda Norte", "reader")]


def test_a_user_without_companies_gets_an_empty_list(client, dev_user, make_company):
    make_company("Nadie me ha invitado")
    response = client.get("/companies")
    assert response.status_code == 200
    assert response.json() == []


# --- Crear -------------------------------------------------------------------

def test_creating_a_company_makes_the_user_its_owner(client, db, dev_user):
    response = client.post("/companies", json={"name": "Mi tienda"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Mi tienda"
    assert body["role"] == "owner"
    membership = db.get(CompanyMembership, (body["id"], dev_user.id))
    assert membership.role is Role.OWNER


def test_a_new_company_can_be_opened_and_appears_in_the_list(client, dev_user):
    created = client.post("/companies", json={"name": "Mi tienda"}).json()

    assert client.get(f"/companies/{created['id']}").json() == created
    assert client.get("/companies").json() == [created]


def test_the_name_is_trimmed(client, dev_user):
    response = client.post("/companies", json={"name": "  Mi tienda  "})
    assert response.json()["name"] == "Mi tienda"


@pytest.mark.parametrize("name", ["", "   ", "x" * 201])
def test_an_empty_or_too_long_name_is_rejected(client, dev_user, name):
    response = client.post("/companies", json={"name": name})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]


def test_two_companies_may_share_a_name(client, dev_user):
    # Dos negocios distintos pueden llamarse igual; se distinguen por su identificador.
    first = client.post("/companies", json={"name": "Mi tienda"}).json()
    second = client.post("/companies", json={"name": "Mi tienda"}).json()
    assert first["id"] != second["id"]


# --- Editar: zona horaria (D24) ----------------------------------------------

def test_a_new_company_uses_madrid_time_unless_told_otherwise(client, dev_user):
    assert client.post("/companies", json={"name": "A"}).json()["timezone"] == "Europe/Madrid"
    created = client.post("/companies", json={"name": "B", "timezone": "Europe/London"}).json()
    assert created["timezone"] == "Europe/London"


def test_the_owner_can_change_the_name_and_time_zone(client, dev_user):
    company = client.post("/companies", json={"name": "Mi tienda"}).json()

    response = client.patch(f"/companies/{company['id']}", json={"timezone": "Atlantic/Canary"})

    assert response.status_code == 200
    assert (response.json()["name"], response.json()["timezone"]) == ("Mi tienda", "Atlantic/Canary")
    assert client.patch(f"/companies/{company['id']}", json={"name": " Otra "}).json()["name"] == "Otra"


def test_an_unknown_time_zone_is_rejected(client, dev_user):
    company = client.post("/companies", json={"name": "Mi tienda"}).json()
    for request in (lambda: client.post("/companies", json={"name": "X", "timezone": "Marte/Olimpo"}),
                    lambda: client.patch(f"/companies/{company['id']}", json={"timezone": "Marte/Olimpo"})):
        response = request()
        assert response.status_code == 422
        assert "Zona horaria desconocida" in response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_owners_and_admins_can_edit_the_company(client, dev_user, make_company, join, role):
    company = make_company("Tienda")
    join(dev_user, company, role)

    response = client.patch(f"/companies/{company.id}", json={"timezone": "Europe/London"})

    assert response.status_code == 403
    assert "empresa" in response.json()["detail"]
