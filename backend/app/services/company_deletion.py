"""Borrar una empresa, con 7 días de margen (D61).

- Solo un propietario, con su contraseña y el nombre exacto de la empresa.
- Desde ese momento nadie entra en ella: `require_access` la trata como inexistente, y
  las invitaciones pendientes dejan de valer. Los datos siguen ahí.
- Durante el margen, cualquier propietario puede cancelarlo y todo vuelve a estar igual.
- Pasado el margen, el trabajador borra las líneas e incidencias por bloques, los
  archivos originales y, al final, la empresa con todo lo que queda. Las cuentas de sus
  miembros no se tocan. Las copias de seguridad la conservan hasta que caducan (D65).

Ver y cancelar los borrados pendientes ocurre fuera de la empresa, con el rol
propietario de la conexión: por eso filtran siempre por el usuario.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import Company, CompanyMembership, ImportBatch, ImportIssue, Role, ImportedLine, User
from app.services import activity
from app.services.activity import Action
from app.services import auth
from app.services.access import CompanyAccess, Permission
from app.services.errors import NotFound
from app.services.storage import Storage, as_storage

DELETION_MARGIN = timedelta(days=7)
PURGE_CHUNK_ROWS = 50_000

# Como en cleanup.py: si sus archivos no se pueden borrar, cuánto se espera para
# reintentarlo, y cuándo le toca a cada empresa. En memoria de este proceso.
RETRY_AFTER = timedelta(minutes=5)
_retry_at: dict[uuid.UUID, datetime] = {}

logger = logging.getLogger(__name__)


class WrongName(Exception):
    """El nombre escrito para confirmar no es el de la empresa."""

    def __init__(self) -> None:
        super().__init__(_("El nombre escrito no coincide con el de la empresa."))


@dataclass(frozen=True, slots=True)
class PendingDeletion:
    company_id: uuid.UUID
    name: str
    timezone: str
    delete_after: datetime


def request_deletion(session: Session, *, access: CompanyAccess, user: User, password: str,
                     name: str, now: datetime | None = None) -> PendingDeletion:
    """Cierra la empresa y programa su borrado. Hace commit."""
    access.require(Permission.DELETE_COMPANY)
    auth.check_password(session, user, password)
    company = session.scalar(select(Company).where(Company.id == access.company_id)
                             .with_for_update().execution_options(populate_existing=True))
    if name.strip() != company.name:
        raise WrongName()
    company.delete_after = (now or _now()) + DELETION_MARGIN
    pending = PendingDeletion(company.id, company.name, company.timezone, company.delete_after)
    activity.record(session, company_id=company.id, user_id=access.user_id,
                    action=Action.COMPANY_DELETION_REQUESTED, target=company.name)
    session.commit()
    logger.info("Empresa %s: borrado programado", pending.company_id,
                extra={"company_id": pending.company_id})
    return pending


def list_pending(session: Session, *, user_id: uuid.UUID,
                 now: datetime | None = None) -> list[PendingDeletion]:
    """Las empresas del usuario, como propietario, que todavía se pueden recuperar."""
    rows = session.execute(
        select(Company.id, Company.name, Company.timezone, Company.delete_after)
        .where(*_recoverable(user_id, now or _now()))
        .order_by(Company.delete_after, Company.id))
    return [PendingDeletion(*row) for row in rows]


def cancel_deletion(session: Session, *, user_id: uuid.UUID, company_id: uuid.UUID,
                    now: datetime | None = None) -> None:
    """Devuelve el acceso a la empresa. Solo durante el margen: después ya se está borrando."""
    company = session.scalar(
        select(Company).where(Company.id == company_id, *_recoverable(user_id, now or _now()))
        .with_for_update().execution_options(populate_existing=True))
    if company is None:
        raise NotFound(_("esta empresa no está pendiente de borrar o ya no se puede recuperar"))
    company.delete_after = None
    activity.record(session, company_id=company.id, user_id=user_id,
                    action=Action.COMPANY_DELETION_CANCELLED, target=company.name)
    session.commit()
    logger.info("Empresa %s: borrado cancelado", company_id, extra={"company_id": company_id})


def _recoverable(user_id: uuid.UUID, now: datetime) -> tuple:
    owned = select(CompanyMembership.company_id).where(CompanyMembership.user_id == user_id,
                                                       CompanyMembership.role == Role.OWNER)
    return Company.delete_after > now, Company.id.in_(owned)


# --- El trabajador -----------------------------------------------------------------------

def purge_next_company(session: Session, *, storage: Storage | Path, now: datetime | None = None,
                       chunk_rows: int = PURGE_CHUNK_ROWS) -> uuid.UUID | None:
    """Borra un bloque de la siguiente empresa cuyo margen ha pasado. Hace commit.

    Devuelve el id de la empresa, o None si no hay nada que borrar ahora. Varios
    trabajadores a la vez no atienden la misma: FOR UPDATE SKIP LOCKED. Si los archivos
    de una no se pueden borrar, se pasa a las demás durante RETRY_AFTER.
    """
    now = now or _now()
    waiting = [waiting_id for waiting_id, retry_at in _retry_at.items() if now < retry_at]
    company_id = session.scalar(
        select(Company.id).where(Company.delete_after <= now, Company.id.not_in(waiting))
        .order_by(Company.delete_after, Company.id).limit(1).with_for_update(skip_locked=True))
    if company_id is None:
        session.commit()
        return None

    done = _purge_step(session, company_id, storage=as_storage(storage), now=now,
                       chunk_rows=chunk_rows)
    return None if done is None else company_id


def purge_company(session: Session, *, company_id: uuid.UUID, storage: Storage | Path,
                  chunk_rows: int = PURGE_CHUNK_ROWS) -> None:
    """Borra entera, ya, una empresa cuyo `delete_after` ha pasado. Hace commit. Si sus archivos
    no se pueden borrar, lo termina después el trabajador.

    El trabajador puede haber empezado ya con ella: en cada bloque se espera a que suelte la
    fila de la empresa, y si la ha borrado entera, no queda nada que hacer."""
    storage = as_storage(storage)
    done: bool | None = False
    while done is False:
        if session.scalar(select(Company.id).where(Company.id == company_id)
                          .with_for_update()) is None:
            session.commit()
            return
        done = _purge_step(session, company_id, storage=storage, now=_now(),
                           chunk_rows=chunk_rows)


def _purge_step(session: Session, company_id: uuid.UUID, *, storage: Storage, now: datetime,
                chunk_rows: int) -> bool | None:
    """Un bloque del borrado. True: ya no queda nada; False: queda; None: fallaron sus
    archivos y hay que reintentarlo más tarde.

    Quien llama tiene bloqueada la fila de la empresa (FOR UPDATE) en esta transacción: dos
    borrados a la vez de la misma se esperarían el uno al otro y PostgreSQL cortaría uno."""
    for model in (ImportedLine, ImportIssue):
        chunk = select(model.id).where(model.company_id == company_id).limit(chunk_rows)
        if session.execute(delete(model).where(model.id.in_(chunk.scalar_subquery()))).rowcount:
            session.commit()
            return False

    # Los archivos antes que la empresa: si fallan, la fila sigue ahí para reintentarlo.
    # Ya no hay vuelta atrás: el margen ha pasado y no se puede cancelar.
    prefix = f"{company_id}/"
    try:
        storage.delete_prefix(prefix)
    except Exception as exc:    # noqa: BLE001 — OSError en disco, ClientError en S3.
        session.rollback()
        _retry_at[company_id] = now + RETRY_AFTER
        logger.error("Empresa %s: no se pudieron borrar sus archivos en %s; se reintentará: %s",
                     company_id, storage.where(prefix), exc)
        return None
    # Las cargas antes que la empresa: impiden borrar los perfiles que usaron.
    session.execute(delete(ImportBatch).where(ImportBatch.company_id == company_id))
    session.execute(delete(Company).where(Company.id == company_id))
    session.commit()
    _retry_at.pop(company_id, None)
    logger.info("Empresa %s: borrada con todos sus datos", company_id,
                extra={"company_id": company_id})
    return True


def _now() -> datetime:
    return datetime.now(timezone.utc)
