"""Claves para subir archivos sin entrar en la aplicación (D93).

Una clave es de una empresa y solo sirve para una cosa: subir un archivo de ventas con uno de
sus perfiles, que se trata como cualquier otro, o uno de existencias (D140). No lee, no confirma y no gestiona
nada: ningún otro endpoint mira la cabecera donde viaja.

Vale mientras quien la creó siga pudiendo gestionar la empresa (propietario o administrador):
esa persona vio la clave, así que al quitarle el acceso no puede conservar una puerta abierta.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import _
from app.core.config import get_settings
from app.models import CompanyMembership, ImportProfile, User
from app.models.api_keys import ApiKey
from app.services import activity
from app.services.activity import Action
from app.services import auth, profiles
from app.services.access import (AccessDenied, CompanyAccess, Permission, permissions_for,
                                 require_access)
from app.services.errors import NotFound

PREFIX = "ifk_"     # Para reconocerla si aparece donde no debe.


class InvalidApiKey(Exception):
    """La clave no existe, está revocada, es de otra empresa o ya no vale. Siempre lo mismo."""

    def __init__(self) -> None:
        super().__init__(_("La clave no es válida. Crea una nueva en «Ajustes»."))


@dataclass(frozen=True, slots=True)
class KeyInfo:
    id: uuid.UUID
    name: str
    kind: str           # sales o stock (D140).
    profile_id: uuid.UUID | None
    profile_name: str | None
    created_by_name: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    status: str         # active, revoked o without_owner.


def create(session: Session, *, access: CompanyAccess, name: str,
           profile_id: uuid.UUID | None) -> tuple[KeyInfo, str]:
    """La clave nueva y, por única vez, su texto. Sin perfil, es de existencias (D140). Hace commit."""
    access.require(Permission.MANAGE_COMPANY)
    access.require(Permission.IMPORT)       # D92: una clave sirve para importar.
    if profile_id is not None:
        profiles.get_usable_profile(session, access=access, profile_id=profile_id)
    token = PREFIX + secrets.token_urlsafe(32)
    key = ApiKey(company_id=access.company_id, name=name, profile_id=profile_id,
                 kind="stock" if profile_id is None else "sales",
                 token_hash=auth.digest(token), created_by=access.user_id)
    session.add(key)
    session.flush()
    info = next(info for info in list_keys(session, access=access) if info.id == key.id)
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.KEY_CREATED, target=name)
    session.commit()
    return info, token


def list_keys(session: Session, *, access: CompanyAccess) -> list[KeyInfo]:
    """Las claves de la empresa, también las revocadas, la más reciente primero."""
    access.require(Permission.MANAGE_COMPANY)
    rows = session.execute(
        select(ApiKey, ImportProfile.name, User, CompanyMembership.role)
        .outerjoin(ImportProfile, ImportProfile.id == ApiKey.profile_id)
        .outerjoin(User, User.id == ApiKey.created_by)
        .outerjoin(CompanyMembership, (CompanyMembership.user_id == ApiKey.created_by)
                   & (CompanyMembership.company_id == ApiKey.company_id))
        .where(ApiKey.company_id == access.company_id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
        .execution_options(populate_existing=True))
    return [KeyInfo(id=key.id, name=key.name, kind=key.kind, profile_id=key.profile_id, profile_name=profile_name,
                    created_by_name=user.display_name if user else None, created_at=key.created_at,
                    last_used_at=key.last_used_at, revoked_at=key.revoked_at,
                    status=("revoked" if key.revoked_at else
                            "active" if user and _may_use(role, user.email) else "without_owner"))
            for key, profile_name, user, role in rows]


def revoke(session: Session, *, access: CompanyAccess, key_id: uuid.UUID) -> None:
    """Deja de valer al momento. Repetirlo no cambia nada. Hace commit."""
    access.require(Permission.MANAGE_COMPANY)
    key = session.scalar(select(ApiKey).where(ApiKey.id == key_id,
                                              ApiKey.company_id == access.company_id))
    if key is None:
        raise NotFound(_("esta clave no existe"))
    if key.revoked_at is None:
        key.revoked_at = func.now()
        activity.record(session, company_id=access.company_id, user_id=access.user_id,
                        action=Action.KEY_REVOKED, target=key.name)
        session.commit()


def authenticate(session: Session, *, token: str,
                 company_id: uuid.UUID) -> tuple[CompanyAccess, ApiKey]:
    """El acceso con el que sube esa clave a esa empresa, y apunta su uso. Hace commit.

    El acceso es el de quien la creó, así que valen sus mismos frenos: la prueba (D94) y la
    empresa cerrada (D61)."""
    key = session.scalar(select(ApiKey).where(ApiKey.token_hash == auth.digest(token),
                                              ApiKey.company_id == company_id,
                                              ApiKey.revoked_at.is_(None))
                         .execution_options(populate_existing=True))
    if key is None or key.created_by is None:
        raise InvalidApiKey()
    try:
        access = require_access(session, user_id=key.created_by, company_id=company_id)
    except AccessDenied:
        raise InvalidApiKey() from None
    if not _may_use(access.role, session.get(User, key.created_by).email):
        raise InvalidApiKey()
    key.last_used_at = func.now()
    session.commit()
    return access, key


def _may_use(role, email: str) -> bool:
    """Si quien la creó puede seguir gestionando la empresa. La prueba no cuenta aquí: se
    comprueba al subir, para decir por qué. La cuenta compartida (D66), nunca."""
    if role is None or auth.is_shared_account(get_settings(), email):
        return False
    return Permission.MANAGE_COMPANY in permissions_for(role, analysts_can_import=False)
