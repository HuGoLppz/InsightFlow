"""Vistas guardadas (D103)."""

import pytest
from sqlalchemy import func, select

from app.models import Role, SavedView

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


def url(company, view_id=None):
    return f"/companies/{company.id}/saved-views" + (f"/{view_id}" if view_id else "")


def save(client, company, **data):
    return client.post(url(company), json={"name": "Francia", "screen": "panel"} | data)


def other_view(db, make_user, join, company, *, shared, role=Role.ANALYST, email="otra@example.com"):
    user = make_user(email)
    join(user, company, role)
    view = SavedView(company_id=company.id, user_id=user.id, name="De otra", screen="products",
                     params={}, shared=shared)
    db.add(view)
    db.commit()
    return user, view


def test_a_view_keeps_the_screen_and_its_filters(client, company):
    params = {"periodo": "last30", "pais": "FR", "comparar": "anual"}

    created = save(client, company, params=params, name="  Francia, 30 días  ")

    assert created.status_code == 201, created.text
    assert created.json() | {"id": None} == {
        "id": None, "name": "Francia, 30 días", "screen": "panel", "params": params, "shared": False,
        "mine": True, "owner_name": "Usuario de desarrollo", "can_delete": True}
    assert client.get(url(company)).json() == [created.json()]


@pytest.mark.parametrize("name", ["tienda", "canal", "vendedor", "proveedor", "marca", "pago"])
@pytest.mark.parametrize("screen", ["panel", "products", "origins", "returns", "customers", "schedule"])
def test_every_filter_is_kept_on_every_screen(client, company, screen, name):
    created = save(client, company, screen=screen, params={name: "label:uno"})

    assert created.status_code == 201, created.text
    assert created.json()["params"] == {name: "label:uno"}


@pytest.mark.parametrize("screen", ["products", "countries", "origins", "customers", "report"])
@pytest.mark.parametrize("params", [
    {"comparar": "anterior"}, {"comparar": "anual"},
    {"comparar": "fechas", "comparar_desde": "2026-01-01", "comparar_hasta": "2026-01-31"}])
def test_the_comparison_of_a_list_or_a_report_is_kept(client, company, screen, params):
    """D120: en las listas y en los informes también se guarda con qué se compara."""
    definition = {"agrupar": "product", "columnas": "net_sales"} if screen == "report" else {}
    created = save(client, company, screen=screen, params=params | definition)

    assert created.status_code == 201, created.text
    assert created.json()["params"] == params | definition


@pytest.mark.parametrize("value", ["nada", "auto"])
def test_not_comparing_and_the_usual_comparison_are_kept(client, company, value):
    """D130: sin elegir nada se compara; por eso «no comparar» se guarda dicho."""
    created = save(client, company, params={"comparar": value})

    assert created.status_code == 201, created.text
    assert created.json()["params"] == {"comparar": value}


@pytest.mark.parametrize("data", [
    {"screen": "https://example.com"}, {"screen": "ajustes"},
    {"params": {"url": "https://example.com"}},
    {"params": {"orden": "//example.com"}},
    {"params": {"comparar": "anual"}, "screen": "schedule"},
    {"params": {"periodo": "ayer"}}, {"params": {"desde": "2026-02-30"}},
    {"params": {"pais": "x" * 201}}, {"name": "x" * 61}, {"name": "   "},
])
def test_only_known_screens_and_filters_are_saved(client, company, data):
    assert save(client, company, **data).status_code == 422
    assert client.get(url(company)).json() == []


def test_shared_views_are_seen_by_the_company_and_private_ones_are_not(
        client, db, company, make_user, join):
    other_view(db, make_user, join, company, shared=True)
    _, private = other_view(db, make_user, join, company, shared=False, email="tres@example.com")

    listed = client.get(url(company)).json()

    assert [(v["name"], v["mine"], v["can_delete"]) for v in listed] == [("De otra", False, True)]
    # La privada de otra persona, para los demás no existe, ni para el propietario.
    assert client.delete(url(company, private.id)).status_code == 404
    assert client.patch(url(company, private.id), json={"name": "x"}).status_code == 404


def test_only_its_author_changes_a_view_but_a_manager_can_remove_a_shared_one(
        client, db, company, make_user, join):
    _, view = other_view(db, make_user, join, company, shared=True)

    assert client.patch(url(company, view.id), json={"name": "Mía"}).status_code == 403
    assert client.delete(url(company, view.id)).status_code == 204
    assert client.get(url(company)).json() == []


def test_a_reader_saves_its_own_but_cannot_remove_others(client, db, dev_user, make_company,
                                                          make_user, join):
    company = make_company()
    join(dev_user, company, Role.READER)
    _, view = other_view(db, make_user, join, company, shared=True)

    mine = save(client, company)
    changed = client.patch(url(company, mine.json()["id"]), json={"shared": True, "name": "Otra"})

    assert mine.status_code == 201
    assert (changed.json()["name"], changed.json()["shared"]) == ("Otra", True)
    assert client.delete(url(company, view.id)).status_code == 403


def test_at_most_fifty_per_person(client, db, company, dev_user):
    db.add_all(SavedView(company_id=company.id, user_id=dev_user.id, name=str(n), screen="panel",
                         params={}) for n in range(50))
    db.commit()

    response = save(client, company)

    assert response.status_code == 409
    assert "50 vistas" in response.json()["detail"]


def test_leaving_the_company_removes_the_views_of_that_person(client, db, company, make_user, join):
    user, _ = other_view(db, make_user, join, company, shared=True)

    assert client.delete(f"/companies/{company.id}/members/{user.id}").status_code == 204

    assert db.scalar(select(func.count()).select_from(SavedView)) == 0
