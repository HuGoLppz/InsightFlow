"""Líneas de venta que cuentan en los análisis.

Regla 1 de la tarea 3.4 (D20): solo cuentan las líneas de cargas confirmadas.
Las de una carga pendiente de revisar existen en la base de datos, pero ningún
indicador debe verlas. Todo cálculo parte de counted_sales_lines.
"""

from sqlalchemy import Select, select

from app.models import BatchStatus, ImportBatch, SalesLine
from app.services.access import CompanyAccess, Permission


def counted_sales_lines(access: CompanyAccess) -> Select:
    """Consulta de las líneas de la empresa del acceso que cuentan en los análisis."""
    access.require(Permission.VIEW)
    return (select(SalesLine)
            .join(ImportBatch, (ImportBatch.id == SalesLine.import_batch_id)
                  & (ImportBatch.company_id == SalesLine.company_id))
            .where(SalesLine.company_id == access.company_id,
                   ImportBatch.status == BatchStatus.CONFIRMED))
