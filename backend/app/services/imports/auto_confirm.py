"""Confirmar solas las cargas en las que no hay nada que mirar (D138).

Lo activa quien gestiona los perfiles, perfil a perfil. El trabajador, al terminar de leer una
carga, la confirma si nada se sale de lo normal; si algo se sale, se queda pendiente de
revisar, como siempre, y guarda el motivo. Ante la duda, no confirma.

Las líneas que ya están en otra carga se quitan (D137) solo si todas llevan su número de
pedido: sin él, dos ventas distintas del mismo producto podrían parecer la misma.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import StrEnum
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, ImportBatch, ImportedLine, ImportProfile
from app.services.access import AccessDenied, CompanyAccess, Permission, require_access
from app.services.errors import Conflict
from app.services.imports import overlaps, queue
from app.services.indicators import NET_SALES_TYPES

logger = logging.getLogger(__name__)

# Las ventas netas por día, frente a las de las cargas anteriores: de la cuarta parte al cuádruple.
USUAL_TIMES = 4
COMPARED_BATCHES = 10


class Reason(StrEnum):
    """Por qué se queda para revisar. El texto lo pone la pantalla."""
    ERRORS = "errors"                       # Hay filas con errores, que se quedarían fuera.
    FIRST_LOAD = "first_load"               # Nadie ha confirmado aún una con el perfil tal como está.
    NEW_CURRENCY = "new_currency"
    FUTURE_DATES = "future_dates"
    UNUSUAL_AMOUNT = "unusual_amount"       # Mucho más, o mucho menos, que las anteriores.
    UNCLEAR_REPEATS = "unclear_repeats"     # Hay líneas repetidas y alguna no lleva pedido.
    NOTHING_NEW = "nothing_new"             # Todas sus líneas ya están en otra.
    NO_PERMISSION = "no_permission"         # Quien la subió ya no puede importar.


def try_confirm(session: Session, batch_id: uuid.UUID, *, now: datetime | None = None) -> bool:
    """Confirma la carga si su perfil lo pide y no hay nada que mirar. Hace commit."""
    batch = session.get(ImportBatch, batch_id, populate_existing=True)
    if batch is None or batch.status is not BatchStatus.PENDING_REVIEW or (
            batch.profile_id is None and batch.connection_id is None):
        return False
    if batch.connection_id is None and not session.scalar(select(ImportProfile.auto_confirm).where(ImportProfile.id == batch.profile_id)):
        return False
    try:
        access = require_access(session, user_id=batch.created_by, company_id=batch.company_id)
        access.require(Permission.IMPORT)
        reason, repeated = (_look(session, access, batch, now or datetime.now(timezone.utc))
                            if batch.connection_id is None else (_look_at_shop(session, access, batch), False))
        if reason is None:
            queue.confirm_batch(session, access=access, batch_id=batch_id, only_new=repeated,
                                automatic=True)
            return True
    except AccessDenied:
        reason = Reason.NO_PERMISSION
    except Conflict:        # Alguien la ha confirmado o descartado entre medias.
        session.rollback()
        return False
    batch.review_reason = reason
    session.commit()
    logger.info("Carga %s: se queda para revisar (%s)", batch_id, reason,
                extra={"batch_id": batch_id, "review_reason": reason})
    return False


def _look(session: Session, access: CompanyAccess, batch: ImportBatch,
          now: datetime) -> tuple[Reason | None, bool]:
    """Qué hay que mirar, si hay algo, y si trae líneas que ya están en otra carga."""
    summary = batch.summary
    if summary["rows_with_errors"]:
        return Reason.ERRORS, False
    earlier = [row for row in session.scalars(
        select(ImportBatch)
        .where(ImportBatch.company_id == batch.company_id, ImportBatch.profile_id == batch.profile_id,
               ImportBatch.status == BatchStatus.CONFIRMED)
        .order_by(ImportBatch.confirmed_at.desc()).limit(COMPARED_BATCHES))
        # Con el perfil cambiado, el archivo se lee de otra manera: la primera la mira alguien.
        if row.profile_snapshot == batch.profile_snapshot]
    if not earlier:
        return Reason.FIRST_LOAD, False
    if set(summary["currencies"]) - {c for row in earlier for c in row.summary["currencies"]}:
        return Reason.NEW_CURRENCY, False
    if datetime.fromisoformat(summary["last_transaction"]) > now + timedelta(days=1):
        return Reason.FUTURE_DATES, False
    for currency in summary["currencies"]:
        usual = [daily for row in earlier if (daily := _daily_net(row.summary, currency)) is not None]
        if not _looks_usual(_daily_net(summary, currency), usual):
            return Reason.UNUSUAL_AMOUNT, False
    repeated = overlaps.repeated_line_ids(session, access=access, batch_id=batch.id)
    if len(repeated) >= summary["rows_imported"]:
        return Reason.NOTHING_NEW, True
    if repeated and session.scalar(
            select(func.count()).where(ImportedLine.company_id == batch.company_id,
                                       ImportedLine.id.in_(repeated),
                                       ImportedLine.document_id.is_(None))):
        return Reason.UNCLEAR_REPEATS, True
    return None, bool(repeated)


def _look_at_shop(session: Session, access: CompanyAccess, batch: ImportBatch) -> Reason | None:
    """Lo mismo para los pedidos de una tienda conectada (D141). Sin mirar los importes: una
    tanda puede traer dos pedidos viejos que han cambiado, y no se parece a ninguna otra."""
    if batch.summary["rows_with_errors"]:
        return Reason.ERRORS
    if not session.scalar(select(func.count()).where(
            ImportBatch.company_id == batch.company_id, ImportBatch.connection_id == batch.connection_id,
            ImportBatch.status == BatchStatus.CONFIRMED)):
        return Reason.FIRST_LOAD
    # Con un archivo importado a mano que trae los mismos pedidos: se contarían dos veces.
    if overlaps.repeated_line_ids(session, access=access, batch_id=batch.id):
        return Reason.UNCLEAR_REPEATS
    return None


def _daily_net(summary: dict, currency: str) -> Decimal | None:
    """Ventas netas por día entre la primera y la última línea; None si no trae esa moneda."""
    amounts = summary.get("amount_by_currency", {}).get(currency)
    if amounts is None or not summary.get("first_transaction"):
        return None
    first, last = (datetime.fromisoformat(summary[key]) for key in ("first_transaction", "last_transaction"))
    return (sum((Decimal(amounts.get(kind.value, 0)) for kind in NET_SALES_TYPES), Decimal(0))
            / ((last.date() - first.date()).days + 1))


def _looks_usual(daily: Decimal | None, earlier: list[Decimal]) -> bool:
    if daily is None or not earlier:
        return False
    usual = median(earlier)
    if usual <= 0 or daily <= 0:        # Sin una referencia clara, que lo mire alguien.
        return False
    return usual / USUAL_TIMES <= daily <= usual * USUAL_TIMES
