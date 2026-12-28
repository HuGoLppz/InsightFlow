"""La empresa de ejemplo (D92): se crea con ventas inventadas y se borra al momento.

Sus datos pasan por la importación de siempre (perfil, carga y confirmación), así que «Cargas»
y la procedencia de cada cifra son ciertas. Después nadie puede importar en ella (access.py),
y por eso borrarla nunca borra datos de nadie.
"""

from __future__ import annotations

import logging
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import BatchStatus, Company, CompanyMembership, ImportBatch, Role, User
from app.models.company import DEFAULT_TIMEZONE
from app.services import activity
from app.services.activity import Action
from app.services import companies, company_deletion, example_data, profiles, stock, stock_file
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict
from app.services.imports import queue
from app.services.storage import Storage

NAME = "Tienda de ejemplo"     # i18n: no (es un dato de la empresa de ejemplo)
FILENAME = "ventas-de-ejemplo.csv"
STOCK_FILENAME = "existencias-de-ejemplo.csv"
# Una sin carga confirmada después de este rato se quedó a medias: el proceso se cortó.
ABANDONED_AFTER = timedelta(minutes=5)

logger = logging.getLogger(__name__)


class NotAnExample(Conflict):
    def __init__(self) -> None:
        super().__init__(_("Esta empresa no es de ejemplo: se borra desde sus ajustes, con tu "
                         "contraseña."))


def create(session: Session, *, user_id: uuid.UUID, storage: Storage | Path,
           now: datetime | None = None) -> companies.UserCompany:
    """La empresa de ejemplo del usuario: la que ya tiene o una nueva con sus ventas. Hace
    commit."""
    now = now or datetime.now(timezone.utc)
    # Dos peticiones a la vez de la misma persona no crean dos: la segunda espera aquí.
    session.execute(select(User.id).where(User.id == user_id).with_for_update())
    existing = session.scalar(
        select(Company).join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id, CompanyMembership.role == Role.OWNER,
               Company.is_example, Company.delete_after.is_(None))
        .order_by(Company.created_at, Company.id).limit(1))
    if existing is not None:
        if _ready(session, existing.id) or now - existing.created_at < ABANDONED_AFTER:
            found = companies.user_company(existing, Role.OWNER, now=now)
            session.commit()
            return found
        _remove(session, existing.id, storage)
        return create(session, user_id=user_id, storage=storage, now=now)

    company = companies.add_company(session, user_id=user_id, name=NAME,
                                    timezone=DEFAULT_TIMEZONE, is_example=True, now=now)
    activity.record(session, company_id=company.id, user_id=user_id, action=Action.COMPANY_CREATED,
                    target=company.name)
    session.commit()
    company_id = company.id
    try:
        _fill(session, user_id=user_id, company_id=company_id, storage=storage, now=now)
    except BaseException:
        session.rollback()
        _remove(session, company_id, storage)
        raise
    return companies.user_company(session.get(Company, company_id), Role.OWNER, now=now)


def delete(session: Session, *, access: CompanyAccess, storage: Storage | Path) -> None:
    """Borra al momento una empresa de ejemplo. Solo un propietario. Hace commit.

    Cualquier otra empresa lanza NotAnExample sin tocar nada: este camino no pide contraseña
    ni deja recuperar."""
    access.require(Permission.DELETE_COMPANY)
    company = session.scalar(select(Company).where(Company.id == access.company_id)
                             .with_for_update().execution_options(populate_existing=True))
    if company is None:         # Otra petición o el trabajador acaban de borrarla.
        session.commit()
        return
    if not company.is_example:
        raise NotAnExample()
    session.commit()
    _remove(session, access.company_id, storage)


def _remove(session: Session, company_id: uuid.UUID, storage: Storage | Path) -> None:
    company = session.scalar(select(Company).where(Company.id == company_id, Company.is_example)
                             .with_for_update().execution_options(populate_existing=True))
    if company is None:
        return
    # Cerrada y vencida: nadie entra ni se recupera, y si algo falla la termina el trabajador.
    company.delete_after = datetime.now(timezone.utc)
    session.commit()
    company_deletion.purge_company(session, company_id=company_id, storage=storage)


def _ready(session: Session, company_id: uuid.UUID) -> bool:
    return session.scalar(select(ImportBatch.id).where(
        ImportBatch.company_id == company_id,
        ImportBatch.status == BatchStatus.CONFIRMED).limit(1)) is not None


def _fill(session: Session, *, user_id: uuid.UUID, company_id: uuid.UUID,
          storage: Storage | Path, now: datetime) -> None:
    """Importa las ventas inventadas hasta ayer, en la zona horaria de la empresa."""
    # El acceso con el que las mete la aplicación: sin el freno que tienen las personas.
    access = CompanyAccess(company_id=company_id, user_id=user_id, role=Role.OWNER)
    profile = example_data.profile(DEFAULT_TIMEZONE)
    row = profiles.create_profile(session, access=access, profile=profile)
    yesterday = now.astimezone(ZoneInfo(DEFAULT_TIMEZONE)).date() - timedelta(days=1)
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / "ejemplo.csv"
        path.write_text(example_data.build_csv(yesterday), encoding="utf-8", newline="")
        batch = queue.enqueue_import(
            session, access=access, path=path, profile=profile, profile_id=row.id,
            storage=storage, original_filename=FILENAME, start=True)
    batch_id = batch.id
    status = queue.process_batch(session, queue.ClaimedBatch(batch_id, 1), storage=storage)
    if status is not BatchStatus.PENDING_REVIEW:
        raise RuntimeError(f"no se pudieron importar las ventas de ejemplo: {status}")
    queue.confirm_batch(session, access=access, batch_id=batch_id)
    options = stock_file.Options(columns=example_data.STOCK_COLUMNS)
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / "existencias.csv"
        path.write_text(example_data.build_stock_csv(), encoding="utf-8", newline="")
        stock.save(session, access=access, filename=STOCK_FILENAME, snapshot_date=yesterday,
                   currency=example_data.CURRENCY, options=options,
                   parsed=stock_file.parse(path, options))
    logger.info("Empresa %s: creada con ventas de ejemplo", company_id,
                extra={"company_id": company_id})
