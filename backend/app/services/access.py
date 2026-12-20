"""Acceso a los datos de una empresa (InsightFlow.md §5, decisiones D14 y D19).

Toda operación sobre los datos de una empresa recibe un CompanyAccess, y la única
forma prevista de obtenerlo es require_access, que comprueba que el usuario es
miembro de la empresa. Después, cada operación comprueba que el rol del usuario
le permite hacerla.

Así no se puede llamar al servicio con un company_id sin pasar por la
comprobación: «no se confiará en un company_id enviado por el frontend sin
verificar que el usuario tiene acceso a esa empresa» (§5).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CompanyMembership, Role


class Permission(StrEnum):
    VIEW = "view"                       # Consultar datos, cargas e incidencias.
    IMPORT = "import"                   # Importar archivos y revertir cargas.
    MANAGE_PROFILES = "manage_profiles"  # Crear y modificar perfiles de importación.
    MANAGE_COMPANY = "manage_company"    # Cambiar el nombre o la zona horaria de la empresa.
    MANAGE_MEMBERS = "manage_members"    # Ver, invitar, cambiar de rol y quitar miembros (D45).


# D19. Para que el analista pueda importar en el futuro (§5), bastará con
# añadirle el permiso aquí o hacerlo configurable por empresa.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    # D45: el administrador no gestiona a las personas de la empresa.
    Role.ADMIN: frozenset(Permission) - {Permission.MANAGE_MEMBERS},
    Role.ANALYST: frozenset({Permission.VIEW}),
    Role.READER: frozenset({Permission.VIEW}),
}

_ACTIONS = {
    Permission.VIEW: "consultar los datos",
    Permission.IMPORT: "importar archivos ni revertir cargas",
    Permission.MANAGE_PROFILES: "gestionar los perfiles de importación",
    Permission.MANAGE_COMPANY: "cambiar los datos de la empresa",
    Permission.MANAGE_MEMBERS: "gestionar los miembros de la empresa",
}


class AccessDenied(Exception):
    """El usuario no puede hacer esto en esta empresa."""


@dataclass(frozen=True, slots=True)
class CompanyAccess:
    """Prueba de que un usuario es miembro de una empresa, con su rol.

    Créalo solo con require_access.
    """
    company_id: uuid.UUID
    user_id: uuid.UUID
    role: Role

    def require(self, permission: Permission) -> None:
        if permission not in ROLE_PERMISSIONS[self.role]:
            raise AccessDenied(f"el rol «{self.role.value}» no permite {_ACTIONS[permission]} "
                               "en esta empresa")


def require_access(session: Session, *, user_id: uuid.UUID, company_id: uuid.UUID) -> CompanyAccess:
    """Comprueba que el usuario es miembro de la empresa y devuelve su acceso.

    Una empresa ajena y una inexistente dan el mismo error: no se revela qué
    empresas existen.
    """
    role = session.scalar(
        select(CompanyMembership.role)
        .where(CompanyMembership.user_id == user_id, CompanyMembership.company_id == company_id))
    if role is None:
        raise AccessDenied("no tienes acceso a esta empresa")
    return CompanyAccess(company_id=company_id, user_id=user_id, role=role)
