"""«Qué mirar esta semana» (D126): un asunto por tipo, siempre en el mismo orden, y solo los que
tienen algo. Cada cifra es la de su pantalla, con sus mismas reglas; no depende del periodo.

Con filtros de lugar, los avisos no salen (son de toda la empresa) y las existencias, solo si el
filtro es una tienda, que es lo único que saben separar (D131). Los avisos van aparte (`alerts`)
porque cambian sin que cambien las ventas: no se pueden guardar con lo demás (D68).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from app.services import buying_less, indicators, lapsing, product_stopping, stock
from app.services.access import CompanyAccess
from app.services.places import EVERYWHERE, Dimension, Place


class Kind(StrEnum):
    ALERT = "alert"             # D111
    STOCK = "stock"             # D102
    LAPSING = "lapsing"         # D76
    DECLINING = "declining"     # D121
    STOPPING = "stopping"       # D83


@dataclass(frozen=True, slots=True)
class Item:
    kind: Kind
    count: int
    coverage_days: int | None = None        # En las existencias: para cuántos días, como mucho.


@dataclass(frozen=True, slots=True)
class Attention:
    currency: str | None            # La principal: en la que se cuentan clientes y productos (D24).
    items: list[Item]


def attention(session: Session, *, access: CompanyAccess, place: Place = EVERYWHERE) -> Attention:
    """Todo menos los avisos."""
    if indicators.coverage(session, access=access).last_day is None:     # Comprueba el permiso.
        return Attention(None, [])
    currency = stock.default_currency(session, access=access)
    query = {"session": session, "access": access, "currency": currency, "place": place, "limit": 1}
    found = [
        Item(Kind.STOCK, _running_out(session, access, place), stock.DEFAULT_COVERAGE_DAYS),
        Item(Kind.LAPSING, lapsing.customers(**query).total),
        Item(Kind.DECLINING, buying_less.declining(**query).total),
        Item(Kind.STOPPING, product_stopping.products(**query).total),
    ]
    return Attention(currency, [item for item in found if item.count])


def _running_out(session: Session, access: CompanyAccess, place: Place) -> int:
    if place.country or any(dimension is not Dimension.STORE for dimension, _ in place.origins()):
        return 0
    return sum(item.running_out for item in stock.view(session, access=access, place=place).items)
