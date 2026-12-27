"""Claves para preguntar por las cifras desde un asistente de IA (D109).

Una clave es de una empresa y solo sirve para leer por /mcp (app/api/mcp.py). No es una clave de
subida (D93): están en tablas distintas y ninguna vale en el sitio de la otra.

Vale mientras quien la creó siga siendo propietario de la empresa: esa persona vio la clave, así
que al quitarle el acceso no puede conservar una puerta abierta.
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
from app.models import AssistantKey, CompanyMembership, Role, User
from app.services import activity, auth
from app.services.access import AccessDenied, CompanyAccess, Permission, require_access
from app.services.activity import Action
from app.services.errors import NotFound

PREFIX = "ifa_"     # Para reconocerla si aparece donde no debe. Las de subida empiezan por ifk_.


class InvalidAssistantKey(Exception):
    """La clave no existe, está revocada o ya no vale. Siempre lo mismo."""

    def __init__(self) -> None:
        super().__init__(_("La clave no es válida. El propietario de la empresa puede crear otra en "
                         "«Ajustes»."))


@dataclass(frozen=True, slots=True)
class KeyInfo:
    id: uuid.UUID
    name: str
    include_customers: bool
    created_by_name: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    status: str         # active, revoked o without_owner.


def create(session: Session, *, access: CompanyAccess, name: str,
           include_customers: bool) -> tuple[KeyInfo, str]:
    """La clave nueva y, por única vez, su texto. Hace commit."""
    access.require(Permission.MANAGE_ASSISTANTS)
    # D94: anularlas sí se puede.
    access.require_trial(_("el periodo de prueba de esta empresa ha terminado: ya no permite crear "
                           "claves de asistente"))
    token = PREFIX + secrets.token_urlsafe(32)
    key = AssistantKey(company_id=access.company_id, name=name, token_hash=auth.digest(token),
                       include_customers=include_customers, created_by=access.user_id)
    session.add(key)
    session.flush()
    info = next(info for info in list_keys(session, access=access) if info.id == key.id)
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.ASSISTANT_KEY_CREATED, target=name,
                    detail="customers" if include_customers else "")
    session.commit()
    return info, token


def list_keys(session: Session, *, access: CompanyAccess) -> list[KeyInfo]:
    """Las claves de la empresa, también las revocadas, la más reciente primero."""
    access.require(Permission.MANAGE_ASSISTANTS)
    rows = session.execute(
        select(AssistantKey, User, CompanyMembership.role)
        .outerjoin(User, User.id == AssistantKey.created_by)
        .outerjoin(CompanyMembership, (CompanyMembership.user_id == AssistantKey.created_by)
                   & (CompanyMembership.company_id == AssistantKey.company_id))
        .where(AssistantKey.company_id == access.company_id)
        .order_by(AssistantKey.created_at.desc(), AssistantKey.id.desc())
        .execution_options(populate_existing=True))
    return [KeyInfo(id=key.id, name=key.name, include_customers=key.include_customers,
                    created_by_name=user.display_name if user else None, created_at=key.created_at,
                    last_used_at=key.last_used_at, revoked_at=key.revoked_at,
                    status=("revoked" if key.revoked_at else
                            "active" if user and _may_use(role, user.email) else "without_owner"))
            for key, user, role in rows]


def revoke(session: Session, *, access: CompanyAccess, key_id: uuid.UUID) -> None:
    """Deja de valer al momento. Repetirlo no cambia nada. Hace commit."""
    access.require(Permission.MANAGE_ASSISTANTS)
    key = session.scalar(select(AssistantKey).where(AssistantKey.id == key_id,
                                                    AssistantKey.company_id == access.company_id))
    if key is None:
        raise NotFound(_("esta clave no existe"))
    if key.revoked_at is None:
        key.revoked_at = func.now()
        activity.record(session, company_id=access.company_id, user_id=access.user_id,
                        action=Action.ASSISTANT_KEY_REVOKED, target=key.name)
        session.commit()


def authenticate(session: Session, token: str) -> tuple[CompanyAccess, AssistantKey]:
    """El acceso con el que pregunta esa clave, y apunta su uso. Hace commit.

    La empresa la dice la clave, no la petición. El acceso es el de quien la creó, así que
    valen sus mismos frenos, como la empresa cerrada (D61)."""
    key = session.scalar(select(AssistantKey)
                         .where(AssistantKey.token_hash == auth.digest(token),
                                AssistantKey.revoked_at.is_(None))
                         .execution_options(populate_existing=True))
    if key is None or key.created_by is None:
        raise InvalidAssistantKey()
    try:
        access = require_access(session, user_id=key.created_by, company_id=key.company_id)
    except AccessDenied:
        raise InvalidAssistantKey() from None
    if not _may_use(access.role, session.get(User, key.created_by).email):
        raise InvalidAssistantKey()
    key.last_used_at = func.now()
    session.commit()
    return access, key


def _may_use(role: Role | None, email: str) -> bool:
    """Solo un propietario; la cuenta compartida (D66), nunca."""
    return role is Role.OWNER and not auth.is_shared_account(get_settings(), email)
