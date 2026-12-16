"""Perfiles de importación de una empresa (InsightFlow.md §6.3, decisión T2).

Un perfil se guarda como el JSON de ImportProfile, que lo valida al recibirlo.
Editar un perfil no cambia cómo se leyeron las cargas anteriores: cada carga
guarda su propia copia del perfil (profile_snapshot).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ImportProfile as ProfileRow
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict, NotFound
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import builtin_profile_names, load_builtin_profile

_UNIQUE_NAME = "uq_import_profiles_company_id_name"


class ProfileNotFound(NotFound):
    def __init__(self) -> None:
        super().__init__("Perfil no encontrado")


class ProfileNameTaken(Conflict):
    def __init__(self, name: str) -> None:
        super().__init__(f"Esta empresa ya tiene un perfil llamado «{name}»")


def list_templates() -> list[tuple[str, ImportProfile]]:
    """Los perfiles incluidos con la aplicación, para copiarlos a una empresa."""
    return [(key, load_builtin_profile(key)) for key in builtin_profile_names()]


def list_profiles(session: Session, *, access: CompanyAccess) -> list[ProfileRow]:
    access.require(Permission.VIEW)
    return list(session.scalars(
        select(ProfileRow).where(ProfileRow.company_id == access.company_id)
        .order_by(ProfileRow.name, ProfileRow.id)))


def get_profile(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID) -> ProfileRow:
    access.require(Permission.VIEW)
    return _find(session, access, profile_id)


def create_profile(session: Session, *, access: CompanyAccess, profile: ImportProfile) -> ProfileRow:
    access.require(Permission.MANAGE_PROFILES)
    row = ProfileRow(company_id=access.company_id, name=profile.name,
                     definition=profile.model_dump(mode="json"))
    session.add(row)
    _commit(session, profile.name)
    return row


def update_profile(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID,
                   profile: ImportProfile) -> ProfileRow:
    access.require(Permission.MANAGE_PROFILES)
    row = _find(session, access, profile_id)
    row.name = profile.name
    row.definition = profile.model_dump(mode="json")
    _commit(session, profile.name)
    return row


def _find(session: Session, access: CompanyAccess, profile_id: uuid.UUID) -> ProfileRow:
    # Se filtra por la empresa del acceso: un perfil de otra empresa no existe aquí.
    row = session.scalar(select(ProfileRow).where(
        ProfileRow.id == profile_id, ProfileRow.company_id == access.company_id))
    if row is None:
        raise ProfileNotFound()
    return row


def _commit(session: Session, name: str) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig.diag, "constraint_name", None) == _UNIQUE_NAME:
            raise ProfileNameTaken(name) from None
        raise
