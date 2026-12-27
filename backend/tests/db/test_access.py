"""Acceso a los datos de una empresa (tarea 2.7, D14 y D19)."""

import uuid

import pytest

from app.models import CompanyMembership, Role
from app.services.access import AccessDenied, Permission, require_access

pytestmark = pytest.mark.db


def member(db, make_user, company, role: Role, email: str):
    user = make_user(email)
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
    db.flush()
    return user


def test_a_member_gets_access_with_their_role(db, make_company, make_user):
    company = make_company()
    user = member(db, make_user, company, Role.ANALYST, "ana@example.com")

    access = require_access(db, user_id=user.id, company_id=company.id)
    assert (access.company_id, access.user_id, access.role) == (company.id, user.id, Role.ANALYST)


def test_a_user_without_membership_is_denied(db, make_company, make_user):
    company_a, company_b = make_company("A"), make_company("B")
    user_of_a = member(db, make_user, company_a, Role.OWNER, "ana@example.com")

    with pytest.raises(AccessDenied):
        require_access(db, user_id=user_of_a.id, company_id=company_b.id)


def test_an_unknown_company_gives_the_same_answer_as_a_foreign_one(db, make_company, make_user):
    # No se revela qué empresas existen.
    company_a, company_b = make_company("A"), make_company("B")
    user = member(db, make_user, company_a, Role.OWNER, "ana@example.com")

    with pytest.raises(AccessDenied) as foreign:
        require_access(db, user_id=user.id, company_id=company_b.id)
    with pytest.raises(AccessDenied) as unknown:
        require_access(db, user_id=user.id, company_id=uuid.uuid7())
    assert str(foreign.value) == str(unknown.value)


# D19, D45 y D48: qué puede hacer cada rol, sin y con «los analistas pueden importar».
EXPECTED = {
    Role.OWNER: {Permission.VIEW, Permission.EXPORT, Permission.IMPORT, Permission.REVERT, Permission.MANAGE_PROFILES,
                 Permission.MANAGE_COMPANY, Permission.MANAGE_MEMBERS, Permission.DELETE_COMPANY,
                 Permission.DOWNLOAD_ALL,       # D96.
                 Permission.EXPORT_CONTACTS,    # D107: correos de los clientes.
                 Permission.WRITE_NOTES,        # D104.
                 Permission.VIEW_ACTIVITY,      # D116.
                 Permission.MERGE_CODES,        # D118.
                 Permission.MANAGE_ASSISTANTS}, # D109: solo el propietario.
    Role.ADMIN: {Permission.VIEW, Permission.EXPORT, Permission.IMPORT, Permission.REVERT, Permission.MANAGE_PROFILES,
                 Permission.MANAGE_COMPANY, Permission.EXPORT_CONTACTS, Permission.WRITE_NOTES, Permission.VIEW_ACTIVITY,
                 Permission.MERGE_CODES},
    Role.ANALYST: {Permission.VIEW, Permission.EXPORT, Permission.WRITE_NOTES},     # D72: el lector no exporta.
    Role.READER: {Permission.VIEW},
}
# D48: el analista solo gana importar, con los perfiles que ya hay. Nadie más cambia.
EXPECTED_WHEN_ANALYSTS_IMPORT = {**EXPECTED, Role.ANALYST: {Permission.VIEW, Permission.EXPORT, Permission.IMPORT,
                                                         Permission.WRITE_NOTES}}


@pytest.mark.parametrize("analysts_can_import", [False, True])
@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("permission", list(Permission))
def test_each_role_has_exactly_its_permissions(db, make_company, make_user, role, permission,
                                               analysts_can_import):
    company = make_company()
    company.analysts_can_import = analysts_can_import
    user = member(db, make_user, company, role, "ana@example.com")
    access = require_access(db, user_id=user.id, company_id=company.id)
    expected = EXPECTED_WHEN_ANALYSTS_IMPORT if analysts_can_import else EXPECTED

    assert access.permissions == expected[role]
    if permission in expected[role]:
        access.require(permission)
    else:
        with pytest.raises(AccessDenied, match=role.value):
            access.require(permission)


def test_a_new_company_does_not_let_analysts_import(db, make_company):
    # D47: desactivado hasta que el propietario lo active.
    assert make_company().analysts_can_import is False


def test_the_setting_of_another_company_does_not_count(db, make_company, make_user):
    mine, other = make_company("Mía"), make_company("Otra")
    other.analysts_can_import = True
    user = member(db, make_user, mine, Role.ANALYST, "ana@example.com")
    member(db, make_user, other, Role.OWNER, "olga@example.com")

    with pytest.raises(AccessDenied):
        require_access(db, user_id=user.id, company_id=mine.id).require(Permission.IMPORT)
