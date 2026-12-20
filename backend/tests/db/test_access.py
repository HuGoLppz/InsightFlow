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


# D19 y D45: qué puede hacer cada rol.
EXPECTED = {
    Role.OWNER: {Permission.VIEW, Permission.IMPORT, Permission.MANAGE_PROFILES,
                 Permission.MANAGE_COMPANY, Permission.MANAGE_MEMBERS},
    Role.ADMIN: {Permission.VIEW, Permission.IMPORT, Permission.MANAGE_PROFILES,
                 Permission.MANAGE_COMPANY},
    Role.ANALYST: {Permission.VIEW},
    Role.READER: {Permission.VIEW},
}


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("permission", list(Permission))
def test_each_role_has_exactly_its_permissions(db, make_company, make_user, role, permission):
    company = make_company()
    user = member(db, make_user, company, role, "ana@example.com")
    access = require_access(db, user_id=user.id, company_id=company.id)

    if permission in EXPECTED[role]:
        access.require(permission)
    else:
        with pytest.raises(AccessDenied, match=role.value):
            access.require(permission)
