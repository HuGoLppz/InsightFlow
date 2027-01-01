"""Borrar los datos de un solo cliente (D146), cuando lo pide: derecho de supresión.

Sus ventas se quedan, porque son la contabilidad de la empresa, pero ya no dicen de quién son: sin
código, ni correo, ni nombre. Cuentan como las demás ventas sin cliente. También se borran los
archivos originales donde estaba: no se puede quitar a una persona de un archivo ajeno sin
reescribirlo.

No llega a lo que no está aquí: las copias de seguridad, las descargas que alguien tenga y la
tienda conectada, que volvería a traerlo si su pedido cambia.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import (BatchStatus, CodeKind, DismissedMatch, ImportBatch, ImportedLine, MergedCode)
from app.services import activity, merges, saved_results
from app.services.access import CompanyAccess, Permission
from app.services.activity import Action
from app.services.errors import Conflict, NotFound
from app.services.imports.persistence import remove_original, rewrite_lines, summary_of_lines
from app.services.storage import Storage

PERSONAL = ("customer_ref", "customer_email", "customer_name")


@dataclass(frozen=True, slots=True)
class Erased:
    lines: int
    batches: int            # Cargas que lo nombraban: su archivo original se ha borrado.
    files_pending: int      # De ellas, las que tienen un archivo que no se ha podido borrar.


def erase(session: Session, *, access: CompanyAccess, customer: str, storage: Storage | Path) -> Erased:
    """Borra al cliente y a los códigos unidos a él (D118). No se puede deshacer. Hace commit."""
    access.require(Permission.MANAGE_COMPANY)
    unfinished = session.scalar(select(func.count()).where(
        ImportBatch.company_id == access.company_id,
        ImportBatch.status.in_((BatchStatus.QUEUED, BatchStatus.PROCESSING))))
    if unfinished:
        raise Conflict(_("hay cargas leyéndose, que podrían nombrarlo: espera a que terminen"))
    main = merges.main_code(session, access, CodeKind.CUSTOMER, customer)
    codes = {main, *session.scalars(select(MergedCode.code).where(
        MergedCode.company_id == access.company_id, MergedCode.kind == CodeKind.CUSTOMER,
        MergedCode.main_code == main))}
    lines: dict = {}
    for batch_id, line_id in session.execute(
            select(ImportedLine.import_batch_id, ImportedLine.id)
            .where(ImportedLine.company_id == access.company_id, ImportedLine.customer_ref.in_(codes))):
        lines.setdefault(batch_id, []).append(line_id)
    if not lines:
        raise NotFound(_("no hay ninguna venta de ese cliente"))

    batches = []
    for batch_id in sorted(lines):
        batch = session.get(ImportBatch, batch_id, with_for_update=True, populate_existing=True)
        if batch.status in (BatchStatus.PENDING_REVIEW, BatchStatus.CONFIRMED):
            rewrite_lines(session, batch, only=lines[batch_id], blank=PERSONAL)
            batch.summary = summary_of_lines(session, batch)
            batches.append(batch)       # Las revertidas y descartadas las borra el trabajador.
    session.execute(delete(MergedCode).where(
        MergedCode.company_id == access.company_id, MergedCode.kind == CodeKind.CUSTOMER,
        or_(MergedCode.code.in_(codes), MergedCode.main_code.in_(codes))))
    session.execute(delete(DismissedMatch).where(
        DismissedMatch.company_id == access.company_id, DismissedMatch.kind == CodeKind.CUSTOMER,
        or_(DismissedMatch.code_a.in_(codes), DismissedMatch.code_b.in_(codes))))
    # Sin decir de quién: sería volver a guardarlo.
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=Action.CUSTOMER_ERASED)
    saved_results.forget(session, access.company_id)
    session.commit()
    pending = sum(not remove_original(storage, batch, "sin un cliente") for batch in batches)    # i18n: no
    return Erased(sum(map(len, lines.values())), len(batches), pending)
