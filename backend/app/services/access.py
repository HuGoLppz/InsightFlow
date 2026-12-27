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
from datetime import datetime
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.i18n import N_, _, texts
from app.models import Company, CompanyMembership, Role
from app.services import trial
from app.services.trial import Trial


class Permission(StrEnum):
    VIEW = "view"                       # Consultar datos, cargas e incidencias.
    EXPORT = "export"                   # Descargar las tablas en CSV o Excel (D72).
    EXPORT_CONTACTS = "export_contacts"  # Descargar los correos de los clientes (D107).
    IMPORT = "import"                   # Importar archivos, confirmar y descartar cargas.
    REVERT = "revert"                   # Revertir cargas confirmadas (D48).
    MANAGE_PROFILES = "manage_profiles"  # Crear y modificar perfiles de importación.
    MANAGE_COMPANY = "manage_company"    # Cambiar el nombre o la zona horaria de la empresa.
    MANAGE_MEMBERS = "manage_members"    # Ver, invitar, cambiar de rol y quitar miembros (D45).
    DELETE_COMPANY = "delete_company"    # Borrar la empresa entera (D61).
    DOWNLOAD_ALL = "download_all"        # Llevarse todos los datos en un ZIP (D96).
    WRITE_NOTES = "write_notes"          # Escribir notas en los gráficos (D104).
    VIEW_ACTIVITY = "view_activity"      # Ver quién hizo qué (D116).
    MERGE_CODES = "merge_codes"          # Unir clientes o productos repetidos (D118).
    MANAGE_ASSISTANTS = "manage_assistants"  # Claves para preguntar desde un asistente (D109).


# D19. El analista puede además importar si su empresa lo permite (D47, D48):
# ver permissions_for.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    # D45: el administrador no gestiona a las personas de la empresa. D61: ni la borra.
    Role.ADMIN: frozenset(Permission) - {Permission.MANAGE_MEMBERS, Permission.DELETE_COMPANY,
                                        Permission.DOWNLOAD_ALL,
                                        Permission.MANAGE_ASSISTANTS},
    # D107: tampoco descarga los correos de los clientes, que son datos personales.
    # D72: el lector solo ve los datos en pantalla; un archivo descargado ya no se controla.
    Role.ANALYST: frozenset({Permission.VIEW, Permission.EXPORT, Permission.WRITE_NOTES}),
    Role.READER: frozenset({Permission.VIEW}),
}

# D94: lo que queda al acabar la prueba, si el rol ya lo tenía. Ver y descargar, y lo que
# protege los datos: quitar el acceso a alguien y borrar la empresa. Invitar no: lo frena
# create_invitation. Crear claves de asistente tampoco: aquí queda anularlas (D109).
AFTER_TRIAL = frozenset({Permission.VIEW, Permission.EXPORT, Permission.EXPORT_CONTACTS,
                         Permission.MANAGE_MEMBERS,
                         Permission.DELETE_COMPANY, Permission.DOWNLOAD_ALL,
                         Permission.VIEW_ACTIVITY, Permission.MANAGE_ASSISTANTS})

# D92: en la empresa de ejemplo nadie mete datos ni deshace su carga, así que borrarla nunca
# borra datos de nadie. Las claves de subida piden además el permiso de importar.
NOT_IN_EXAMPLE = frozenset({Permission.IMPORT, Permission.REVERT, Permission.MANAGE_PROFILES})
EXAMPLE_MESSAGE = N_("Es una empresa de ejemplo: crea la tuya para importar tus ventas")

_ACTIONS = texts({
    Permission.VIEW: "consultar los datos",
    Permission.EXPORT: "exportar los datos",
    Permission.EXPORT_CONTACTS: "descargar los correos de los clientes",
    Permission.IMPORT: "importar archivos",
    Permission.REVERT: "revertir cargas",
    Permission.MANAGE_PROFILES: "gestionar los perfiles de importación",
    Permission.MANAGE_COMPANY: "cambiar los datos de la empresa",
    Permission.MANAGE_MEMBERS: "gestionar los miembros de la empresa",
    Permission.DELETE_COMPANY: "borrar la empresa",
    Permission.DOWNLOAD_ALL: "descargar todos los datos",
    Permission.WRITE_NOTES: "escribir notas en los gráficos",
    Permission.VIEW_ACTIVITY: "ver el registro de actividad",
    Permission.MERGE_CODES: "unir clientes o productos",
    Permission.MANAGE_ASSISTANTS: "gestionar las claves de asistente",
})


def permissions_for(role: Role, *, analysts_can_import: bool,
                    trial_ended: bool = False, example: bool = False) -> frozenset[Permission]:
    """Lo que puede hacer un rol en una empresa, con su ajuste de D47 y su prueba (D94), y sin
    lo que no se hace en una de ejemplo (D92).

    D48: con el ajuste, el analista importa, confirma y descarta con los perfiles que
    ya hay; no revierte ni gestiona perfiles.
    """
    permissions = ROLE_PERMISSIONS[role]
    if role is Role.ANALYST and analysts_can_import:
        permissions |= {Permission.IMPORT}
    if example:
        permissions -= NOT_IN_EXAMPLE
    return permissions & AFTER_TRIAL if trial_ended else permissions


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
    # D94: la prueba de la empresa, si la tiene, al dar el acceso.
    trial: Trial | None = None
    # D92: la empresa de ejemplo.
    is_example: bool = False

    @property
    def trial_ended(self) -> bool:
        return self.trial is not None and self.trial.ended

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_for(self.role, analysts_can_import=self.analysts_can_import,
                               trial_ended=self.trial_ended, example=self.is_example)

    def require(self, permission: Permission) -> None:
        if permission not in self.permissions:
            if self.is_example and permission in NOT_IN_EXAMPLE and permission in permissions_for(
                    self.role, analysts_can_import=self.analysts_can_import):
                raise AccessDenied(_(EXAMPLE_MESSAGE))
            if permission in permissions_for(self.role, analysts_can_import=self.analysts_can_import):
                self.require_trial(_("el periodo de prueba de esta empresa ha terminado: ya no permite "
                                     "{action}", action=_ACTIONS[permission]))
            raise AccessDenied(_("el rol «{role}» no permite {action} en esta empresa",
                                 role=self.role.value, action=_ACTIONS[permission]))

    def require_trial(self, message: str) -> None:
        """Falla, con ese mensaje, si la prueba de la empresa ha terminado (D94)."""
        if self.trial_ended:
            raise AccessDenied(message)


def require_access(session: Session, *, user_id: uuid.UUID, company_id: uuid.UUID,
                   now: datetime | None = None) -> CompanyAccess:
    """Comprueba que el usuario es miembro de la empresa y devuelve su acceso.

    Una empresa ajena y una inexistente dan el mismo error: no se revela qué
    empresas existen.
    """
    row = session.execute(
        select(CompanyMembership.role, Company.analysts_can_import, Company.trial_ends_at,
               Company.is_example)
        .join(Company, Company.id == CompanyMembership.company_id)
        .where(CompanyMembership.user_id == user_id, CompanyMembership.company_id == company_id,
               Company.delete_after.is_(None))).first()     # D61: cerrada, para nadie existe.
    if row is None:
        raise AccessDenied(_("no tienes acceso a esta empresa"))
    return CompanyAccess(company_id=company_id, user_id=user_id, role=row.role,
                         analysts_can_import=row.analysts_can_import,
                         trial=trial.of(row.trial_ends_at, now=now), is_example=row.is_example)
