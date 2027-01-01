"""Registro de actividad de una empresa (D116).

Cada servicio que cambia algo de una empresa llama a `record` antes de su commit: el apunte
queda en la misma transacción que la acción, y si una falla, la otra tampoco queda. La
aplicación solo añade y lee (la migración le quita UPDATE y DELETE); el trabajador borra lo
de más de 12 meses. tests/api/test_activity_routes.py exige que cada ruta que escribe deje
su apunte o diga por qué no.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import delete, literal, select, text, tuple_
from sqlalchemy.orm import Session
from sqlalchemy.types import DateTime

from app.i18n import _
from app.models import ActivityLog, User
from app.services.access import CompanyAccess, Permission
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor

KEEP = "12 months"


class Action(StrEnum):
    """Lo que se apunta. Lo de antes del punto es el tipo, por el que se filtra."""
    COMPANY_CREATED = "company.created"
    COMPANY_UPDATED = "company.updated"
    COMPANY_DELETION_REQUESTED = "company.deletion_requested"
    COMPANY_DELETION_CANCELLED = "company.deletion_cancelled"
    TARGETS_UPDATED = "company.targets_updated"
    BENCHMARK_JOINED = "company.benchmark_joined"
    BENCHMARK_LEFT = "company.benchmark_left"
    MEMBER_INVITED = "member.invited"
    INVITATION_REVOKED = "member.invitation_revoked"
    MEMBER_JOINED = "member.joined"
    MEMBER_ROLE_CHANGED = "member.role_changed"
    MEMBER_REMOVED = "member.removed"
    MEMBER_LEFT = "member.left"
    MEMBER_ACCOUNT_DELETED = "member.account_deleted"
    PROFILE_CREATED = "profile.created"
    PROFILE_UPDATED = "profile.updated"
    PROFILE_DELETED = "profile.deleted"
    PROFILE_ARCHIVED = "profile.archived"
    PROFILE_RESTORED = "profile.restored"
    PROFILE_AUTO_CONFIRM_ON = "profile.auto_confirm_on"
    PROFILE_AUTO_CONFIRM_OFF = "profile.auto_confirm_off"
    IMPORT_UPLOADED = "import.uploaded"
    IMPORT_CONFIRMED = "import.confirmed"
    IMPORT_AUTO_CONFIRMED = "import.auto_confirmed"
    IMPORT_DISCARDED = "import.discarded"
    IMPORT_REVERTED = "import.reverted"
    KEY_CREATED = "api_key.created"
    KEY_REVOKED = "api_key.revoked"
    SHOP_CONNECTED = "connection.created"
    SHOP_DISCONNECTED = "connection.removed"
    SHOP_REFETCHED = "connection.refetched"
    ASSISTANT_KEY_CREATED = "assistant_key.created"
    ASSISTANT_KEY_REVOKED = "assistant_key.revoked"
    REPORT_SUBSCRIBED = "report.subscribed"
    REPORT_UNSUBSCRIBED = "report.unsubscribed"
    DOWNLOAD_SCHEDULED = "download.scheduled"
    DOWNLOAD_CANCELLED = "download.cancelled"
    VIEW_SHARED = "view.shared"
    VIEW_UNSHARED = "view.unshared"
    VIEW_CHANGED = "view.changed"
    VIEW_DELETED = "view.deleted"
    NOTE_CREATED = "note.created"
    NOTE_CHANGED = "note.changed"
    NOTE_DELETED = "note.deleted"
    STOCK_UPLOADED = "stock.uploaded"
    STOCK_DELETED = "stock.deleted"
    LEAD_TIME_SET = "stock.lead_time"
    CUSTOMER_ERASED = "customer.erased"
    ALERTS_SUBSCRIBED = "alert.subscribed"
    ALERTS_UNSUBSCRIBED = "alert.unsubscribed"
    CODES_MERGED = "merge.created"
    CODES_SEPARATED = "merge.undone"


KINDS = frozenset(action.split(".")[0] for action in Action)


@dataclass(frozen=True, slots=True)
class Entry:
    id: uuid.UUID
    created_at: datetime
    user_name: str | None     # None si la cuenta se ha borrado.
    action: str
    target: str
    detail: str


def record(session: Session, *, company_id: uuid.UUID, user_id: uuid.UUID, action: Action,
           target: str = "", detail: str = "") -> None:
    """Añade el apunte a la transacción en curso; no hace commit."""
    session.add(ActivityLog(company_id=company_id, user_id=user_id, action=action.value,
                            target=target, detail=detail))


def list_entries(session: Session, *, access: CompanyAccess, kind: str | None = None,
                 limit: int = 50, after: str | None = None) -> Page[Entry]:
    """Lo más reciente primero, por páginas. Propietario y administradores."""
    access.require(Permission.VIEW_ACTIVITY)
    query = (select(ActivityLog.id, ActivityLog.created_at, User.display_name, ActivityLog.action,
                    ActivityLog.target, ActivityLog.detail)
             .outerjoin(User, User.id == ActivityLog.user_id)
             .where(ActivityLog.company_id == access.company_id,
                    ActivityLog.created_at >= _oldest(datetime.now(timezone.utc)))
             .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
             .limit(limit + 1))
    if kind is not None:
        if kind not in KINDS:
            raise ValueError(_("ese tipo de actividad no existe"))
        query = query.where(ActivityLog.action.startswith(f"{kind}.", autoescape=True))
    if after is not None:
        try:
            created, last = decode_cursor(after, "activity")
            key = (datetime.fromisoformat(created), uuid.UUID(last))
        except (TypeError, ValueError, AttributeError):
            raise InvalidCursor() from None
        query = query.where(tuple_(ActivityLog.created_at, ActivityLog.id) < key)
    rows = [Entry(*row) for row in session.execute(query)]
    # El sector se guardó en español; se enseña en el idioma de quien mira (D119).
    rows = [replace(row, detail=_(row.detail)) if row.action == Action.BENCHMARK_JOINED else row
            for row in rows]
    more, rows = len(rows) > limit, rows[:limit]
    cursor = encode_cursor("activity", [rows[-1].created_at.isoformat(), str(rows[-1].id)]) if more else None
    return Page(items=rows, next_cursor=cursor)


def purge_old(session: Session, *, now: datetime) -> int:
    """Borra lo de más de 12 meses, de todas las empresas. Lo llama el trabajador."""
    deleted = session.execute(delete(ActivityLog).where(ActivityLog.created_at < _oldest(now))).rowcount
    session.commit()
    return deleted


def _oldest(now: datetime):
    return literal(now, DateTime(timezone=True)) - text(f"INTERVAL '{KEEP}'")
