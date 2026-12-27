"""Líneas de venta que cuentan en los análisis.

Regla 1 de la tarea 3.4 (D20): solo cuentan las líneas de cargas confirmadas.
Las de una carga pendiente de revisar existen en la base de datos, pero ningún
indicador debe verlas. Todo cálculo parte de counted_sales_lines.

SalesLine ya trae los códigos de cliente y de producto unidos (D118): no hay que hacer nada
más para que un análisis los tenga en cuenta.
"""

from sqlalchemy import Select, select

from app.models import BatchStatus, ImportBatch, SalesLine
from app.services.access import CompanyAccess, Permission


def counted_sales_lines(access: CompanyAccess) -> Select:
    """Consulta de las líneas de la empresa del acceso que cuentan en los análisis.

    Para agregar, cambia las columnas y conserva el filtro:

        counted_sales_lines(access).with_only_columns(func.sum(SalesLine.amount))

    No envuelvas la consulta en una subconsulta para después referirte a
    SalesLine fuera de ella: PostgreSQL cruzaría la subconsulta con la tabla
    entera (un producto cartesiano).
    """
    access.require(Permission.VIEW)
    return (select(SalesLine)
            .join(ImportBatch, (ImportBatch.id == SalesLine.import_batch_id)
                  & (ImportBatch.company_id == SalesLine.company_id))
            .where(SalesLine.company_id == access.company_id,
                   ImportBatch.status == BatchStatus.CONFIRMED))
