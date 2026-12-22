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

from app.models import Company, CompanyMembership, Role


class Permission(StrEnum):
    VIEW = "view"                       # Consultar datos, cargas e incidencias.
    EXPORT = "export"                   # Descargar las tablas en CSV o Excel (D72).
    IMPORT = "import"                   # Importar archivos, confirmar y descartar cargas.
    REVERT = "revert"                   # Revertir cargas confirmadas (D48).
    MANAGE_PROFILES = "manage_profiles"  # Crear y modificar perfiles de importación.
    MANAGE_COMPANY = "manage_company"    # Cambiar el nombre o la zona horaria de la empresa.
    MANAGE_MEMBERS = "manage_members"    # Ver, invitar, cambiar de rol y quitar miembros (D45).
    DELETE_COMPANY = "delete_company"    # Borrar la empresa entera (D61).


# D19. El analista puede además importar si su empresa lo permite (D47, D48):
# ver permissions_for.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    # D45: el administrador no gestiona a las personas de la empresa. D61: ni la borra.
    Role.ADMIN: frozenset(Permission) - {Permission.MANAGE_MEMBERS, Permission.DELETE_COMPANY},
    # D72: el lector solo ve los datos en pantalla; un archivo descargado ya no se controla.
    Role.ANALYST: frozenset({Permission.VIEW, Permission.EXPORT}),
    Role.READER: frozenset({Permission.VIEW}),
}

_ACTIONS = {
    Permission.VIEW: "consultar los datos",
    Permission.EXPORT: "exportar los datos",
    Permission.IMPORT: "importar archivos",
    Permission.REVERT: "revertir cargas",
    Permission.MANAGE_PROFILES: "gestionar los perfiles de importación",
    Permission.MANAGE_COMPANY: "cambiar los datos de la empresa",
    Permission.MANAGE_MEMBERS: "gestionar los miembros de la empresa",
    Permission.DELETE_COMPANY: "borrar la empresa",
}


def permissions_for(role: Role, *, analysts_can_import: bool) -> frozenset[Permission]:
    """Lo que puede hacer un rol en una empresa, con su ajuste de D47.

    D48: con el ajuste, el analista importa, confirma y descarta con los perfiles que
    ya hay; no revierte ni gestiona perfiles.
    """
    permissions = ROLE_PERMISSIONS[role]
    if role is Role.ANALYST and analysts_can_import:
        permissions |= {Permission.IMPORT}
    return permissions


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
    # D47: el ajuste de la empresa, leído al dar el acceso.
    analysts_can_import: bool = False

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_for(self.role, analysts_can_import=self.analysts_can_import)

    def require(self, permission: Permission) -> None:
        if permission not in self.permissions:
            raise AccessDenied(f"el rol «{self.role.value}» no permite {_ACTIONS[permission]} "
                               "en esta empresa")


def require_access(session: Session, *, user_id: uuid.UUID, company_id: uuid.UUID) -> CompanyAccess:
    """Comprueba que el usuario es miembro de la empresa y devuelve su acceso.

    Una empresa ajena y una inexistente dan el mismo error: no se revela qué
    empresas existen.
    """
    row = session.execute(
        select(CompanyMembership.role, Company.analysts_can_import)
        .join(Company, Company.id == CompanyMembership.company_id)
        .where(CompanyMembership.user_id == user_id, CompanyMembership.company_id == company_id,
               Company.delete_after.is_(None))).first()     # D61: cerrada, para nadie existe.
    if row is None:
        raise AccessDenied("no tienes acceso a esta empresa")
    return CompanyAccess(company_id=company_id, user_id=user_id, role=row.role,
                         analysts_can_import=row.analysts_can_import)
