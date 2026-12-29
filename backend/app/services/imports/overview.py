"""Qué trae un archivo que ya se reconoce, antes de importarlo (D133).

Cuántas ventas, de qué días y por cuánto, con el mismo motor que la importación y sin guardar
nada: el usuario ve si es el archivo que quería. En un archivo largo solo se miran las primeras
`MAX_ROWS` filas, y `complete` lo dice: la validación entera la hace la importación.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.services.imports.canonical import CanonicalLine, LineType
from app.services.imports.issues import Issue
from app.services.imports.pipeline import stream_import
from app.services.imports.profile import ImportProfile
from app.services.imports.source import open_source
from app.services.indicators import NET_SALES_TYPES

MAX_ROWS = 20_000       # Unos dos segundos.


@dataclass(frozen=True)
class Overview:
    rows_read: int
    rows_with_errors: int
    warnings: int
    sales: int                          # Líneas de venta.
    orders: int | None                  # Pedidos con alguna venta; None si alguna no trae pedido.
    net_sales: dict[str, Decimal]       # Por moneda: nunca se suman (D24).
    first_transaction: datetime | None
    last_transaction: datetime | None
    complete: bool                      # False: el archivo tiene más filas que las leídas.


class _Orders:
    """Recibe las líneas y solo se queda con los pedidos distintos."""

    def __init__(self) -> None:
        self.found: set[str] = set()
        self.unknown = False

    def lines(self, lines: list[CanonicalLine]) -> None:
        for line in lines:
            if line.line_type is not LineType.SALE:
                continue
            if line.document_id is None:
                self.unknown = True
            else:
                self.found.add(line.document_id)

    def issues(self, issues: list[Issue]) -> None:
        pass


def overview_of(path: Path | str, profile: ImportProfile) -> Overview:
    path = Path(path)
    orders = _Orders()
    summary = stream_import(path, profile, orders, stop_after=MAX_ROWS)
    complete = summary.rows_read < MAX_ROWS
    if not complete:
        with open_source(path, profile) as source:
            complete = all(position < MAX_ROWS for position, _ in enumerate(source.rows))
    return Overview(
        rows_read=summary.rows_read, rows_with_errors=summary.rows_with_errors,
        warnings=summary.rows_with_warnings,
        sales=summary.line_type_counts.get(LineType.SALE, 0),
        orders=None if orders.unknown else len(orders.found),
        net_sales={currency: sum((by_type.get(t, Decimal(0)) for t in NET_SALES_TYPES), Decimal(0))
                   for currency, by_type in summary.amount_by_currency.items()},
        first_transaction=summary.first_transaction, last_transaction=summary.last_transaction,
        complete=complete)
