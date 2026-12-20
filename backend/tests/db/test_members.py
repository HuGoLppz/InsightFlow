"""Miembros de una empresa: listar, cambiar el rol, quitar y salir (D45 y D46)."""

import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role, User
from app.services import members
from app.services.access import AccessDenied, require_access
from app.services.errors import Conflict, NotFound

pytestmark = pytest.mark.db


@pytest.fixture
def company(make_company):
    return make_company("Tienda")


@pytest.fixture
def add(db, make_user, company):
    """Crea un usuario y lo hace miembro de la empresa con un rol."""
    def add(email: str, role: Role, to: Company | None = None) -> User:
        user = make_user(email)
        db.add(CompanyMembership(company_id=(to or company).id, user_id=user.id, role=role))
        db.flush()
        return user
    return add


def access(db, user, company):
    return require_access(db, user_id=user.id, company_id=company.id)


def roles(db, company) -> dict[str, Role]:
    db.expire_all()
    rows = db.execute(select(User.email, CompanyMembership.role)
                      .join(CompanyMembership, CompanyMembership.user_id == User.id)
                      .where(CompanyMembership.company_id == company.id))
    return dict(rows.all())


# --- Listar ----------------------------------------------------------------------

def test_the_owner_sees_every_member_with_their_role(db, company, add, make_company):
    owner = add("olga@example.com", Role.OWNER)
    add("bea@example.com", Role.READER)
    add("ana@example.com", Role.ANALYST)
    add("ajeno@example.com", Role.OWNER, to=make_company("Otra"))

    listed = members.list_members(db, access=access(db, owner, company))

    # Por email; los de otra empresa no aparecen.
    assert [(m.email, m.role) for m in listed] == [
        ("ana@example.com", Role.ANALYST), ("bea@example.com", Role.READER),
        ("olga@example.com", Role.OWNER)]
    assert listed[2].user_id == owner.id
    assert listed[2].display_name == "Usuario de desarrollo"
    assert listed[2].joined_at is not None


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner_manages_members(db, company, add, role):
    # D45: el administrador importa y gestiona perfiles, pero no las personas.
    add("olga@example.com", Role.OWNER)
    user = add("ana@example.com", role)
    target = add("bea@example.com", Role.READER)
    user_access = access(db, user, company)

    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        members.list_members(db, access=user_access)
    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        members.change_role(db, access=user_access, user_id=target.id, role=Role.ADMIN)
    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        members.remove_member(db, access=user_access, user_id=target.id)
    assert roles(db, company)["bea@example.com"] is Role.READER


# --- Cambiar el rol --------------------------------------------------------------

def test_the_owner_changes_the_role_of_a_member(db, company, add):
    owner = add("olga@example.com", Role.OWNER)
    ana = add("ana@example.com", Role.ANALYST)

    changed = members.change_role(db, access=access(db, owner, company), user_id=ana.id,
                                  role=Role.ADMIN)

    assert (changed.email, changed.role) == ("ana@example.com", Role.ADMIN)
    assert roles(db, company)["ana@example.com"] is Role.ADMIN


def test_the_owner_can_name_another_owner(db, company, add):
    # D46: puede haber varios propietarios.
    owner = add("olga@example.com", Role.OWNER)
    ana = add("ana@example.com", Role.ADMIN)

    members.change_role(db, access=access(db, owner, company), user_id=ana.id, role=Role.OWNER)

    assert roles(db, company) == {"olga@example.com": Role.OWNER, "ana@example.com": Role.OWNER}


def test_the_last_owner_cannot_stop_being_owner(db, company, add):
    owner = add("olga@example.com", Role.OWNER)
    add("ana@example.com", Role.ADMIN)

    with pytest.raises(Conflict, match="sin propietario"):
        members.change_role(db, access=access(db, owner, company), user_id=owner.id,
                            role=Role.ADMIN)
    assert roles(db, company)["olga@example.com"] is Role.OWNER


def test_with_two_owners_one_can_stop_being_owner(db, company, add):
    olga = add("olga@example.com", Role.OWNER)
    ana = add("ana@example.com", Role.OWNER)

    members.change_role(db, access=access(db, olga, company), user_id=ana.id, role=Role.READER)

    assert roles(db, company) == {"olga@example.com": Role.OWNER, "ana@example.com": Role.READER}


def test_keeping_the_owner_role_of_the_last_owner_is_not_a_conflict(db, company, add):
    owner = add("olga@example.com", Role.OWNER)

    changed = members.change_role(db, access=access(db, owner, company), user_id=owner.id,
                                  role=Role.OWNER)

    assert changed.role is Role.OWNER


def test_a_user_who_is_not_a_member_is_not_found(db, company, add, make_company):
    owner = add("olga@example.com", Role.OWNER)
    other = make_company("Otra")
    outsider = add("ajeno@example.com", Role.READER, to=other)
    owner_access = access(db, owner, company)

    for user_id in (outsider.id, uuid.uuid7()):
        with pytest.raises(NotFound, match="no es miembro"):
            members.change_role(db, access=owner_access, user_id=user_id, role=Role.ADMIN)
        with pytest.raises(NotFound, match="no es miembro"):
            members.remove_member(db, access=owner_access, user_id=user_id)
    # Su rol en la otra empresa no cambia.
    assert roles(db, other) == {"ajeno@example.com": Role.READER}


# --- Quitar ----------------------------------------------------------------------

def test_the_owner_removes_a_member_who_then_loses_access(db, company, add):
    owner = add("olga@example.com", Role.OWNER)
    bea = add("bea@example.com", Role.READER)

    members.remove_member(db, access=access(db, owner, company), user_id=bea.id)

    assert roles(db, company) == {"olga@example.com": Role.OWNER}
    with pytest.raises(AccessDenied):
        access(db, bea, company)
    # La cuenta sigue existiendo: solo pierde el acceso a esta empresa.
    assert db.get(User, bea.id) is not None


def test_the_last_owner_cannot_be_removed(db, company, add):
    owner = add("olga@example.com", Role.OWNER)

    with pytest.raises(Conflict, match="sin propietario"):
        members.remove_member(db, access=access(db, owner, company), user_id=owner.id)
    assert roles(db, company) == {"olga@example.com": Role.OWNER}


def test_an_owner_can_remove_another_owner(db, company, add):
    olga = add("olga@example.com", Role.OWNER)
    ana = add("ana@example.com", Role.OWNER)

    members.remove_member(db, access=access(db, olga, company), user_id=ana.id)

    assert roles(db, company) == {"olga@example.com": Role.OWNER}


# --- Salir de la empresa ----------------------------------------------------------

@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_any_member_can_leave(db, company, add, role):
    add("olga@example.com", Role.OWNER)
    ana = add("ana@example.com", role)

    members.leave(db, access=access(db, ana, company))

    assert roles(db, company) == {"olga@example.com": Role.OWNER}


def test_the_last_owner_cannot_leave(db, company, add):
    owner = add("olga@example.com", Role.OWNER)
    add("ana@example.com", Role.ADMIN)

    with pytest.raises(Conflict, match="sin propietario"):
        members.leave(db, access=access(db, owner, company))
    assert roles(db, company)["olga@example.com"] is Role.OWNER


def test_an_owner_can_leave_if_another_owner_remains(db, company, add):
    olga = add("olga@example.com", Role.OWNER)
    add("ana@example.com", Role.OWNER)

    members.leave(db, access=access(db, olga, company))

    assert roles(db, company) == {"ana@example.com": Role.OWNER}


# --- Dos propietarios a la vez (D46) -------------------------------------------
# Si dos propietarios se quitaran el rol el uno al otro a la vez, cada uno vería
# que queda otro y la empresa se quedaría sin ninguno. Los cambios de miembros
# de una empresa se hacen de uno en uno: cada uno bloquea antes la empresa.

@pytest.fixture
def two_owners(engine):
    with Session(engine) as session:
        company = Company(name="Concurrencia de miembros")
        olga = User(email="olga.concurrencia@example.com", display_name="Olga")
        ana = User(email="ana.concurrencia@example.com", display_name="Ana")
        session.add_all([company, olga, ana])
        session.flush()
        session.add_all([CompanyMembership(company_id=company.id, user_id=u.id, role=Role.OWNER)
                         for u in (olga, ana)])
        session.commit()
        ids = company.id, olga.id, ana.id
    yield ids
    with Session(engine) as session:
        for model, key in ((Company, ids[0]), (User, ids[1]), (User, ids[2])):
            session.delete(session.get(model, key))
        session.commit()


@pytest.mark.parametrize("operation", ["change_role", "remove_member", "leave"])
def test_member_changes_wait_for_the_company_lock(engine, two_owners, operation):
    company_id, olga_id, ana_id = two_owners
    with Session(engine) as first, Session(engine) as second:
        # Otro cambio de miembros está a medias: tiene la empresa bloqueada.
        first.scalars(select(Company).where(Company.id == company_id).with_for_update()).one()

        second.execute(text("SET lock_timeout = '200ms'"))
        olga = require_access(second, user_id=olga_id, company_id=company_id)
        with pytest.raises(OperationalError, match="lock timeout"):
            if operation == "change_role":
                members.change_role(second, access=olga, user_id=ana_id, role=Role.READER)
            elif operation == "remove_member":
                members.remove_member(second, access=olga, user_id=ana_id)
            else:
                members.leave(second, access=olga)
