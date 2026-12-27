"""El registro de actividad: quién lo lee, el filtro, las páginas y los 12 meses (D116)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.db.tenancy import enter_company, leave_company
from app.models import ActivityLog, Role
from app.services import activity

pytestmark = pytest.mark.db

NOW = datetime.now(timezone.utc)


@pytest.fixture
def member(db, dev_user, make_company, join):
    def enter(role=Role.OWNER):
        company = make_company()
        join(dev_user, company, role)
        db.commit()
        return company
    return enter


def add(db, company, user_id=None, action="profile.created", target="x", age=timedelta()):
    db.add(ActivityLog(company_id=company.id, user_id=user_id, action=action, target=target,
                       created_at=NOW - age))
    db.commit()


def listed(client, company, **params):
    response = client.get(f"/companies/{company.id}/activity", params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("role, status", [(Role.OWNER, 200), (Role.ADMIN, 200),
                                          (Role.ANALYST, 403), (Role.READER, 403)])
def test_only_owners_and_admins_read_it(client, member, role, status):
    company = member(role)
    assert client.get(f"/companies/{company.id}/activity").status_code == status


def test_newest_first_by_pages_and_by_type(client, db, member, dev_user):
    company = member()
    add(db, company, dev_user.id, target="tercero", age=timedelta(days=3))
    add(db, company, None, action="import.confirmed", target="segundo", age=timedelta(days=2))
    add(db, company, dev_user.id, target="primero", age=timedelta(days=1))

    first = listed(client, company, limit=2)
    second = listed(client, company, limit=2, cursor=first["next_cursor"])

    assert [e["target"] for e in first["items"] + second["items"]] == ["primero", "segundo", "tercero"]
    assert second["next_cursor"] is None
    assert first["items"][1]["user_name"] is None          # «Usuario eliminado».
    assert first["items"][0]["user_name"] == "Usuario de desarrollo"
    assert [e["target"] for e in listed(client, company, kind="import")["items"]] == ["segundo"]
    assert client.get(f"/companies/{company.id}/activity", params={"kind": "%"}).status_code == 422
    assert client.get(f"/companies/{company.id}/activity", params={"cursor": "no"}).status_code == 422


def test_more_than_twelve_months_old_is_neither_shown_nor_kept(client, db, member):
    company = member()
    add(db, company, target="viejo", age=timedelta(days=367))
    add(db, company, target="de hace 11 meses", age=timedelta(days=330))

    assert [e["target"] for e in listed(client, company)["items"]] == ["de hace 11 meses"]
    assert activity.purge_old(db, now=NOW) == 1
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 1


@pytest.mark.parametrize("statement", ["UPDATE activity_log SET target = 'otro'", "DELETE FROM activity_log"])
def test_the_application_can_only_add_and_read(db, member, statement):
    company = member()
    add(db, company)
    enter_company(db, company.id)
    try:
        with pytest.raises(DBAPIError, match="permission denied|permiso denegado"):
            with db.begin_nested():
                db.execute(text(statement))
    finally:
        leave_company(db)


def test_an_action_that_fails_leaves_no_entry(client, db, member):
    company = member()
    # El nombre de un perfil repetido falla al guardar: el apunte no puede quedar.
    from app.services.imports.profiles import load_builtin_profile
    profile = load_builtin_profile("tpv_tienda").model_dump(mode="json")
    assert client.post(f"/companies/{company.id}/profiles", json=profile).status_code == 201
    assert client.post(f"/companies/{company.id}/profiles", json=profile).status_code == 409

    assert [e["action"] for e in listed(client, company)["items"]] == ["profile.created"]
