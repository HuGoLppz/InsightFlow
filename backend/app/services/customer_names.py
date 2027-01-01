"""Los nombres de los clientes (D142), para enseñarlos junto a su código.

Es un dato personal: lo ve quien ve las ventas de la empresa, pero no está en el buscador, ni en
las respuestas guardadas de los análisis, ni en lo que puede leer un asistente (D109). Por eso se
pide aparte, y solo para los códigos que hay en la pantalla.
"""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import BatchStatus, CodeKind, ImportBatch, ImportedLine, MergedCode
from app.services.access import CompanyAccess, Permission

MAX_REFS = 500


def names_of(session: Session, *, access: CompanyAccess, refs: Collection[str]) -> dict[str, str]:
    """De cada código, el nombre de su compra más reciente que lo traiga. Los que no, no salen.

    El del propio código va antes que el de uno unido a él (D118)."""
    access.require(Permission.VIEW)
    if not refs:
        return {}
    main_of = {ref: ref for ref in refs} | dict(session.execute(
        select(MergedCode.code, MergedCode.main_code)
        .where(MergedCode.company_id == access.company_id, MergedCode.kind == CodeKind.CUSTOMER,
               MergedCode.main_code.in_(refs))).all())
    found = session.execute(
        select(ImportedLine.customer_ref, ImportedLine.customer_name)
        .join(ImportBatch, ImportBatch.id == ImportedLine.import_batch_id)
        .where(ImportedLine.company_id == access.company_id,
               ImportedLine.customer_ref.in_(main_of), ImportedLine.customer_name.is_not(None),
               ImportBatch.status == BatchStatus.CONFIRMED)
        .ext(distinct_on(ImportedLine.customer_ref))
        .order_by(ImportedLine.customer_ref, ImportedLine.transaction_date.desc(),
                  ImportedLine.id.desc())).all()
    names: dict[str, str] = {}
    for ref, name in sorted(found, key=lambda row: row[0] != main_of[row[0]]):
        names.setdefault(main_of[ref], name)
    return names
