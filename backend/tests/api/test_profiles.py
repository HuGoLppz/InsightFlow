"""Perfiles de importación de una empresa (tarea 3.3, D19)."""

import uuid

import pytest

from app.models import CompanyMembership, Role
from app.models import ImportProfile as ProfileRow
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db


def template(key: str = "online_retail", **changes) -> dict:
    """Definición de una plantilla incluida, en JSON, con los cambios indicados."""
    definition = load_builtin_profile(key).model_dump(mode="json")
    definition.update(changes)
    return definition


@pytest.fixture
def company(dev_user, make_company, join):
    """Empresa de la que el usuario de desarrollo es propietario."""
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


def url(company, profile_id=None) -> str:
    base = f"/companies/{company.id}/profiles"
    return base if profile_id is None else f"{base}/{profile_id}"


# --- Plantillas --------------------------------------------------------------

def test_the_builtin_templates_are_listed_with_their_definition(client, dev_user):
    response = client.get("/profile-templates")

    assert response.status_code == 200
    templates = {t["key"]: t["definition"] for t in response.json()}
    assert {"online_retail", "tpv_tienda"} <= set(templates)
    assert ImportProfile.model_validate(templates["tpv_tienda"]) == load_builtin_profile("tpv_tienda")


# --- Crear y consultar -------------------------------------------------------

def test_a_profile_created_from_a_template_keeps_its_definition(client, company):
    response = client.post(url(company), json=template(name="Ventas web"))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Ventas web"
    assert body["definition"] == template(name="Ventas web")


def test_a_created_profile_can_be_read_and_appears_in_the_list(client, company):
    created = client.post(url(company), json=template(name="Ventas web")).json()

    assert client.get(url(company, created["id"])).json() == created
    listed = client.get(url(company)).json()
    assert [(p["id"], p["name"]) for p in listed] == [(created["id"], "Ventas web")]


def test_the_list_is_ordered_by_name(client, company):
    for name in ("Tienda", "Almacén", "Web"):
        client.post(url(company), json=template(name=name))
    assert [p["name"] for p in client.get(url(company)).json()] == ["Almacén", "Tienda", "Web"]


def test_an_inconsistent_profile_is_rejected_with_the_reason(client, company):
    # Lee una columna de estado sin decir cómo traducir sus valores (D12).
    columns = template()["columns"] | {"status": "Estado"}
    response = client.post(url(company), json=template(columns=columns))

    assert response.status_code == 422
    assert "status_values" in response.json()["detail"][0]["msg"]


def test_two_profiles_of_a_company_cannot_share_a_name(client, company):
    client.post(url(company), json=template(name="Ventas web"))
    response = client.post(url(company), json=template(name="Ventas web"))

    assert response.status_code == 409
    assert "Ventas web" in response.json()["detail"]


def test_two_companies_may_use_the_same_profile_name(client, dev_user, company, make_company, join):
    other = make_company("Tienda Norte")
    join(dev_user, other)
    client.post(url(company), json=template(name="Ventas web"))
    assert client.post(url(other), json=template(name="Ventas web")).status_code == 201


def test_an_unknown_profile_is_not_found(client, company):
    assert client.get(url(company, uuid.uuid7())).status_code == 404


# --- Editar ------------------------------------------------------------------

def test_editing_replaces_the_definition(client, company):
    created = client.post(url(company), json=template(name="Ventas web")).json()

    response = client.put(url(company, created["id"]),
                          json=template(name="Ventas web", notes="Exportación de diciembre"))

    assert response.status_code == 200
    assert client.get(url(company, created["id"])).json()["definition"]["notes"] == \
        "Exportación de diciembre"


def test_renaming_to_a_name_in_use_is_a_conflict(client, company):
    client.post(url(company), json=template(name="Tienda"))
    web = client.post(url(company), json=template(name="Web")).json()

    response = client.put(url(company, web["id"]), json=template(name="Tienda"))

    assert response.status_code == 409
    assert client.get(url(company, web["id"])).json()["name"] == "Web"


def test_an_inconsistent_edit_is_rejected_and_the_profile_is_unchanged(client, company):
    created = client.post(url(company), json=template(name="Web")).json()

    response = client.put(url(company, created["id"]), json=template(name="Web", timezone="Marte/Olimpo"))

    assert response.status_code == 422
    assert client.get(url(company, created["id"])).json() == created


def test_editing_a_profile_does_not_change_how_past_batches_were_read(
        client, db, company, make_batch):
    created = client.post(url(company), json=template(name="Web")).json()
    profile = db.get(ProfileRow, uuid.UUID(created["id"]))
    batch = make_batch(company, profile)
    snapshot = dict(batch.profile_snapshot)

    client.put(url(company, created["id"]), json=template(name="Web", currency="EUR"))

    db.refresh(batch)
    assert batch.profile_snapshot == snapshot


# --- Permisos (D19) ----------------------------------------------------------

@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_analysts_and_readers_can_see_profiles_but_not_change_them(
        client, db, dev_user, make_company, join, role):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    created = client.post(url(company), json=template(name="Web")).json()
    # El usuario pasa a tener solo un rol de consulta.
    membership = db.get(CompanyMembership, (company.id, dev_user.id))
    membership.role = role
    db.flush()

    assert client.get(url(company)).status_code == 200
    assert client.get(url(company, created["id"])).status_code == 200
    for response in (client.post(url(company), json=template(name="Otro")),
                     client.put(url(company, created["id"]), json=template(name="Web", notes="x"))):
        assert response.status_code == 403
        assert "perfiles" in response.json()["detail"]


# --- Aislamiento -------------------------------------------------------------

def test_a_profile_of_another_company_is_not_found_even_for_a_member_of_both(
        client, dev_user, company, make_company, join):
    # El usuario es miembro de las dos empresas, pero el perfil se pide a través de la que no es suya.
    other = make_company("Tienda Norte")
    join(dev_user, other)
    foreign = client.post(url(other), json=template(name="Web")).json()

    assert client.get(url(company, foreign["id"])).status_code == 404
    assert client.put(url(company, foreign["id"]), json=template(name="Web")).status_code == 404
    assert [p["id"] for p in client.get(url(company)).json()] == []
    assert client.get(url(other, foreign["id"])).json() == foreign


# --- Borrar y archivar (D63) ---------------------------------------------------------

@pytest.fixture
def unused(client, company) -> dict:
    return client.post(url(company), json=template(name="Ventas web")).json()


@pytest.fixture
def used(db, client, company, make_batch, unused) -> dict:
    """Un perfil con el que ya se hizo una carga."""
    make_batch(company, db.get(ProfileRow, uuid.UUID(unused["id"])))
    db.commit()
    return unused


def listed(client, company, **params) -> list[str]:
    return [p["name"] for p in client.get(url(company), params=params).json()]


def test_a_profile_that_was_never_used_is_deleted(client, company, unused):
    [item] = client.get(url(company)).json()
    assert item["in_use"] is False

    assert client.delete(url(company, unused["id"])).status_code == 204

    assert client.get(url(company, unused["id"])).status_code == 404


def test_a_used_profile_cannot_be_deleted_only_archived(client, company, used):
    [item] = client.get(url(company)).json()
    assert item["in_use"] is True

    response = client.delete(url(company, used["id"]))

    assert response.status_code == 409
    assert "archívalo" in response.json()["detail"]
    assert client.get(url(company, used["id"])).status_code == 200


def test_an_archived_profile_is_not_offered_and_can_be_restored(client, company, used):
    archived = client.post(f"{url(company, used['id'])}/archive")

    assert archived.status_code == 200 and archived.json()["archived_at"]
    assert listed(client, company) == []
    assert listed(client, company, include_archived=True) == ["Ventas web"]
    # El historial sigue pudiendo decir con qué perfil se hizo cada carga.
    assert client.get(url(company, used["id"])).json()["name"] == "Ventas web"

    restored = client.post(f"{url(company, used['id'])}/restore")
    assert restored.json()["archived_at"] is None
    assert listed(client, company) == ["Ventas web"]


def test_an_archived_profile_cannot_import_nor_change(client, company, used):
    client.post(f"{url(company, used['id'])}/archive")

    imported = client.post(f"/companies/{company.id}/imports", data={"profile_id": used["id"]},
                           files={"file": ("ventas.csv", b"a;b\n1;2\n", "text/csv")})
    changed = client.put(url(company, used["id"]), json=template(name="Otro"))

    for response in (imported, changed):
        assert response.status_code == 409, response.text
        assert "archivado" in response.json()["detail"]


def test_an_archived_profile_does_not_fit_any_file(client, company, used):
    client.post(f"{url(company, used['id'])}/archive")

    response = client.post(f"/companies/{company.id}/imports/inspect",
                           files={"file": ("ventas.csv", b"a;b\n1;2\n", "text/csv")})

    assert response.json()["profiles"] == []


def test_the_name_of_an_archived_profile_is_still_taken_and_it_says_why(client, company, used):
    client.post(f"{url(company, used['id'])}/archive")

    response = client.post(url(company), json=template(name="Ventas web"))

    assert response.status_code == 409
    assert "archivado" in response.json()["detail"]


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_who_manages_profiles_deletes_or_archives(client, db, dev_user, company, unused, role):
    db.get(CompanyMembership, (company.id, dev_user.id)).role = role
    db.commit()

    assert client.delete(url(company, unused["id"])).status_code == 403
    assert client.post(f"{url(company, unused['id'])}/archive").status_code == 403
    assert client.post(f"{url(company, unused['id'])}/restore").status_code == 403
