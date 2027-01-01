"""Perfiles de importación de una empresa (InsightFlow.md §6.3, decisión T2).

Un perfil se guarda como el JSON de ImportProfile, que lo valida al recibirlo.
Editar un perfil no cambia cómo se leyeron las cargas anteriores: cada carga
guarda su propia copia del perfil (profile_snapshot).

Un perfil que ninguna carga usó se borra. Uno usado se archiva: no se ofrece al
importar ni se puede cambiar, el historial lo conserva y se puede recuperar (D63).
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import ImportBatch
from app.models import ImportProfile as ProfileRow
from app.services import activity
from app.services.activity import Action
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict, NotFound
from app.services.imports.inspection import INVALID_PROFILE
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import builtin_profile_names, load_builtin_profile

logger = logging.getLogger(__name__)

_UNIQUE_NAME = "uq_import_profiles_company_id_name"


class ProfileNotFound(NotFound):
    def __init__(self) -> None:
        super().__init__(_("Perfil no encontrado"))


class ProfileNameTaken(Conflict):
    def __init__(self, name: str, *, archived: bool = False) -> None:
        super().__init__(_(
            "Esta empresa ya tiene un perfil archivado llamado «{name}»: recupéralo en Ajustes "
            "o usa otro nombre" if archived
            else "Esta empresa ya tiene un perfil llamado «{name}»", name=name))


class ProfileInUse(Conflict):
    def __init__(self) -> None:
        super().__init__(_("alguna carga usó este perfil, así que no se puede borrar: archívalo"))


class ProfileInvalid(Conflict):
    """Se guardó antes de que se comprobara algo que hoy se exige."""

    def __init__(self) -> None:
        super().__init__(_(INVALID_PROFILE))


def parse_definition(row: ProfileRow) -> ImportProfile | None:
    """La definición guardada, o None si con las reglas de hoy ya no es válida."""
    try:
        return ImportProfile.model_validate(row.definition)
    except ValidationError:
        logger.warning("Perfil %s: su definición guardada no es válida", row.id)
        return None


class ProfileArchived(Conflict):
    def __init__(self) -> None:
        super().__init__(_("este perfil está archivado: recupéralo antes de usarlo"))


@dataclass(frozen=True, slots=True)
class ListedProfile:
    id: uuid.UUID
    name: str
    updated_at: datetime
    archived_at: datetime | None
    auto_confirm: bool
    in_use: bool


def list_templates() -> list[tuple[str, ImportProfile]]:
    """Los perfiles incluidos con la aplicación, para copiarlos a una empresa."""
    return [(key, load_builtin_profile(key)) for key in builtin_profile_names()]


def list_profiles(session: Session, *, access: CompanyAccess) -> list[ProfileRow]:
    """Los perfiles con los que se puede importar, sin los archivados."""
    access.require(Permission.VIEW)
    return list(session.scalars(
        select(ProfileRow).where(ProfileRow.company_id == access.company_id,
                                 ProfileRow.archived_at.is_(None))
        .order_by(ProfileRow.name, ProfileRow.id)))


def describe_profiles(session: Session, *, access: CompanyAccess,
                      include_archived: bool = False) -> list[ListedProfile]:
    """Los perfiles sin su definición, y si alguna carga los usó."""
    access.require(Permission.VIEW)
    query = (select(ProfileRow.id, ProfileRow.name, ProfileRow.updated_at, ProfileRow.archived_at,
                    ProfileRow.auto_confirm, _in_use().label("in_use"))
             .where(ProfileRow.company_id == access.company_id)
             .order_by(ProfileRow.name, ProfileRow.id))
    if not include_archived:
        query = query.where(ProfileRow.archived_at.is_(None))
    return [ListedProfile(*row) for row in session.execute(query)]


def _in_use():
    return (select(ImportBatch.id)
            .where(ImportBatch.profile_id == ProfileRow.id,
                   ImportBatch.company_id == ProfileRow.company_id)
            .correlate(ProfileRow).exists())


def get_profile(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID) -> ProfileRow:
    access.require(Permission.VIEW)
    return _find(session, access, profile_id)


def get_usable_profile(session: Session, *, access: CompanyAccess,
                       profile_id: uuid.UUID) -> ProfileRow:
    """Un perfil para importar con él: archivado, no vale (D63)."""
    row = get_profile(session, access=access, profile_id=profile_id)
    if row.archived_at is not None:
        raise ProfileArchived()
    return row


def create_profile(session: Session, *, access: CompanyAccess, profile: ImportProfile) -> ProfileRow:
    access.require(Permission.MANAGE_PROFILES)
    row = ProfileRow(company_id=access.company_id, name=profile.name,
                     definition=profile.model_dump(mode="json"))
    session.add(row)
    _record(session, access, Action.PROFILE_CREATED, profile.name)
    _commit(session, access, profile.name)
    return row


def update_profile(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID,
                   profile: ImportProfile) -> ProfileRow:
    access.require(Permission.MANAGE_PROFILES)
    row = get_usable_profile(session, access=access, profile_id=profile_id)
    row.name = profile.name
    row.definition = profile.model_dump(mode="json")
    _record(session, access, Action.PROFILE_UPDATED, profile.name)
    _commit(session, access, profile.name)
    return row


def delete_profile(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID) -> None:
    """Borra un perfil que ninguna carga ha usado (D63)."""
    access.require(Permission.MANAGE_PROFILES)
    row = _find(session, access, profile_id)
    session.delete(row)
    _record(session, access, Action.PROFILE_DELETED, row.name)
    try:
        # La clave foránea de las cargas lo impide si alguna lo usó, aunque sea a la vez.
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ProfileInUse() from None


def set_archived(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID,
                 archived: bool) -> ProfileRow:
    """Archiva o recupera un perfil (D63). Repetirlo no cambia nada."""
    access.require(Permission.MANAGE_PROFILES)
    row = _find(session, access, profile_id)
    if archived != (row.archived_at is not None):
        row.archived_at = func.now() if archived else None
        _record(session, access, Action.PROFILE_ARCHIVED if archived else Action.PROFILE_RESTORED,
                row.name)
        session.commit()
    return row


def set_auto_confirm(session: Session, *, access: CompanyAccess, profile_id: uuid.UUID,
                     enabled: bool) -> ProfileRow:
    """Si las cargas de este perfil se confirman solas (D138). Repetirlo no cambia nada."""
    access.require(Permission.MANAGE_PROFILES)
    row = get_usable_profile(session, access=access, profile_id=profile_id)
    if enabled != row.auto_confirm:
        row.auto_confirm = enabled
        _record(session, access, Action.PROFILE_AUTO_CONFIRM_ON if enabled
                else Action.PROFILE_AUTO_CONFIRM_OFF, row.name)
        session.commit()
    return row


def _record(session: Session, access: CompanyAccess, action: Action, name: str) -> None:
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action,
                    target=name)


def _find(session: Session, access: CompanyAccess, profile_id: uuid.UUID) -> ProfileRow:
    # Se filtra por la empresa del acceso: un perfil de otra empresa no existe aquí.
    row = session.scalar(select(ProfileRow).where(
        ProfileRow.id == profile_id, ProfileRow.company_id == access.company_id))
    if row is None:
        raise ProfileNotFound()
    return row


def _commit(session: Session, access: CompanyAccess, name: str) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig.diag, "constraint_name", None) == _UNIQUE_NAME:
            archived_at = session.scalar(select(ProfileRow.archived_at).where(
                ProfileRow.company_id == access.company_id, ProfileRow.name == name))
            raise ProfileNameTaken(name, archived=archived_at is not None) from None
        raise
