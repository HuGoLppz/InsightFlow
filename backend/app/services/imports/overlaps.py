"""Líneas de una carga que ya están en otra confirmada (D69, IMPORT_FORMAT.md §2.6).

Dos exportaciones que comparten días repiten ventas. Se avisa antes de confirmar y decide el
usuario: confirmar solo las nuevas (D137), contarlas todas o descartar la carga.

Se calcula al consultarlo y no al procesar la carga: entre medias se pueden confirmar o
revertir otras.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy import Numeric, and_, cast, func, literal, or_, select, text
from sqlalchemy.orm import Session, aliased

from app.models import BatchStatus, Company, ImportBatch, ImportedLine
from app.services.access import CompanyAccess
from app.services.imports import persistence

def _same(table: str, name: str) -> str:
    """La igualdad de SQL que da por iguales dos nulos y se puede cruzar con una tabla hash."""
    empty = "'NaN'::numeric" if name == "quantity" else "''"
    if name in ("transaction_date", "amount", "currency"):      # Nunca son nulas.
        return f"{table}.{name} = new.{name}"
    return f"coalesce({table}.{name}, {empty}) = coalesce(new.{name}, {empty})"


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
    removable: int = 0      # Las que quitaría confirmar solo las nuevas (repeated_line_ids).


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
    # Permiso, y 404 si no es suya.
    shop = persistence.get_batch(session, access=access, batch_id=batch_id).connection_id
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
        # Las versiones anteriores de un pedido de la misma tienda se sustituyen: no sobran (D141).
        .where(ImportBatch.connection_id.is_distinct_from(shop) | (shop is None),
               new.company_id == access.company_id, new.import_batch_id == batch_id,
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
        for id_, name, lines, start, end in found],
        removable=len(repeated_line_ids(session, access=access, batch_id=batch_id)))


# Lo que tiene que coincidir, sin el identificador de línea: lo mismo que `same_line`.
_KEY = ("transaction_date", "amount", "currency", "document_id", "product_ref", "customer_ref", "quantity")

_REPEATED = text(f"""
    WITH new AS MATERIALIZED (
        SELECT id, source_row_number, row_part, external_line_id, {", ".join(_KEY)}
        FROM sales_lines WHERE company_id = :company AND import_batch_id = :batch),
    span AS (SELECT min(transaction_date) AS first, max(transaction_date) AS last FROM new),
    old AS MATERIALIZED (
        SELECT l.external_line_id, {", ".join(f"l.{name}" for name in _KEY)}
        FROM sales_lines l
        JOIN import_batches b ON b.id = l.import_batch_id AND b.company_id = l.company_id
        WHERE l.company_id = :company AND l.import_batch_id <> :batch AND b.status = 'confirmed'
          AND (CAST(:shop AS uuid) IS NULL OR b.connection_id IS DISTINCT FROM CAST(:shop AS uuid))
          AND l.transaction_date BETWEEN (SELECT first FROM span) AND (SELECT last FROM span)),
    -- GROUP BY y PARTITION BY dan por iguales dos nulos; un cruce no (_same).
    counted AS (
        SELECT {", ".join(_KEY)}, count(*) AS every, count(*) FILTER (WHERE external_line_id IS NULL) AS unnamed
        FROM old GROUP BY {", ".join(_KEY)}),
    named AS (SELECT DISTINCT external_line_id, {", ".join(_KEY)} FROM old WHERE external_line_id IS NOT NULL),
    marked AS (
        SELECT new.*, named.external_line_id IS NOT NULL AS same_id,
               coalesce(counted.every, 0) AS every, coalesce(counted.unnamed, 0) AS unnamed
        FROM new
        LEFT JOIN counted ON {" AND ".join(_same("counted", name) for name in _KEY)}
        LEFT JOIN named ON named.external_line_id = new.external_line_id
                       AND {" AND ".join(_same("named", name) for name in _KEY)}),
    ranked AS (
        SELECT id, same_id, every, unnamed, external_line_id IS NULL AS anonymous,
               row_number() OVER (PARTITION BY {", ".join(_KEY)}, same_id, external_line_id IS NULL
                                  ORDER BY source_row_number, row_part) AS place,
               count(*) FILTER (WHERE same_id) OVER (PARTITION BY {", ".join(_KEY)}) AS taken,
               count(*) FILTER (WHERE NOT same_id AND external_line_id IS NOT NULL)
                   OVER (PARTITION BY {", ".join(_KEY)}) AS others
        FROM marked)
    SELECT id FROM ranked
    WHERE same_id
       OR (NOT anonymous AND place <= unnamed)
       OR (anonymous AND place <= every - taken - least(others, unnamed))
    ORDER BY id""")


def repeated_line_ids(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID) -> list[int]:
    """Las líneas de la carga que ya están en otra confirmada, emparejadas de una en una (D137).

    Una venta idéntica que el archivo trae tres veces y otra carga, dos, solo sobra dos veces:
    la tercera es nueva. Se quitan las primeras del archivo; son iguales."""
    batch = persistence.get_batch(session, access=access, batch_id=batch_id)    # Permiso, y 404 si no es suya.
    return list(session.scalars(_REPEATED, {"company": access.company_id, "batch": batch_id,
                                            "shop": batch.connection_id}))
