"""Líneas de una carga que ya están en otra confirmada (D69, IMPORT_FORMAT.md §2.6).

Dos exportaciones que comparten días repiten ventas, y sin identificador de línea no hay
una regla segura para quitarlas: se avisa antes de confirmar y decide el usuario.

Se calcula al consultarlo y no al procesar la carga: entre medias se pueden confirmar o
revertir otras.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy import Numeric, and_, cast, func, literal, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import BatchStatus, Company, ImportBatch, ImportedLine
from app.services.access import CompanyAccess
from app.services.imports import persistence

# NaN es igual a sí mismo en PostgreSQL, y ninguna cantidad importada lo es.
_NO_QUANTITY = cast(literal("NaN"), Numeric)


@dataclass(frozen=True, slots=True)
class OverlappingBatch:
    batch_id: uuid.UUID
    source_filename: str
    lines: int              # Líneas de la carga consultada que ya están en esta otra.
    first_day: date         # En la zona horaria de la empresa.
    last_day: date


@dataclass(frozen=True, slots=True)
class Overlaps:
    lines: int              # Cada línea una vez, aunque esté en varias cargas.
    batches: list[OverlappingBatch]


def same_line(old, new):
    """La condición de D69 para que dos líneas de cargas distintas sean la misma venta."""
    return and_(
        old.company_id == new.company_id,
        old.transaction_date == new.transaction_date,
        old.amount == new.amount,
        old.currency == new.currency,
        # Con «is not distinct from» PostgreSQL no podría cruzarlas con una tabla hash.
        *(func.coalesce(getattr(old, name), "") == func.coalesce(getattr(new, name), "")
          for name in ("document_id", "product_ref", "customer_ref")),
        func.coalesce(old.quantity, _NO_QUANTITY) == func.coalesce(new.quantity, _NO_QUANTITY),
        or_(old.external_line_id.is_(None), new.external_line_id.is_(None),
            old.external_line_id == new.external_line_id))


def find(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID) -> Overlaps:
    """Compara fecha y hora, pedido, producto, cliente, cantidad, importe y moneda.

    Dos líneas con identificadores de línea distintos no son la misma, aunque coincidan en todo.
    """
    persistence.get_batch(session, access=access, batch_id=batch_id)    # Permiso, y 404 si no es suya.
    first, last = session.execute(
        select(func.min(ImportedLine.transaction_date), func.max(ImportedLine.transaction_date))
        .where(ImportedLine.company_id == access.company_id, ImportedLine.import_batch_id == batch_id)).one()
    if first is None:
        return Overlaps(0, [])

    new, old = aliased(ImportedLine), aliased(ImportedLine)
    matches = (
        select(new.id.label("line_id"), new.transaction_date.label("moment"), old.import_batch_id.label("batch_id"))
        .join(old, same_line(old, new))
        .join(ImportBatch, and_(ImportBatch.id == old.import_batch_id,
                                ImportBatch.company_id == old.company_id))
        .where(new.company_id == access.company_id, new.import_batch_id == batch_id,
               old.company_id == access.company_id, old.import_batch_id != batch_id,
               old.transaction_date.between(first, last),
               ImportBatch.status == BatchStatus.CONFIRMED)
        .distinct().cte("matches").prefix_with("MATERIALIZED"))

    found = session.execute(
        select(ImportBatch.id, ImportBatch.source_filename, func.count(), func.min(matches.c.moment),
               func.max(matches.c.moment))
        .join(matches, matches.c.batch_id == ImportBatch.id)
        .group_by(ImportBatch.id)
        .order_by(func.count().desc(), ImportBatch.confirmed_at.desc(), ImportBatch.id)).all()
    if not found:
        return Overlaps(0, [])
    total = found[0][2] if len(found) == 1 else session.scalar(
        select(func.count(matches.c.line_id.distinct())))
    zone = ZoneInfo(session.scalar(select(Company.timezone).where(Company.id == access.company_id)))
    return Overlaps(total, [
        OverlappingBatch(id_, name, lines, start.astimezone(zone).date(), end.astimezone(zone).date())
        for id_, name, lines, start, end in found])
