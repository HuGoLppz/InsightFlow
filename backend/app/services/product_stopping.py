"""Productos que se están parando (D83): la regla de los clientes que se pierden (D76).

En una moneda, entra el producto vendido en 3 días distintos o más que lleva sin venderse
más del doble de su intervalo habitual, al menos 30 días y menos de 12 meses, contando
hasta el último día con ventas de la empresa. El archivo no trae existencias: puede que se
agotara o que se dejara de vender a propósito.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services import indicators, lapsing
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period
from app.services.indicators import UNIT_TYPES
from app.services.pagination import Direction, sorted_page
from app.services.places import EVERYWHERE, Place
from app.services.products import ranked_names

DEFINITIONS = texts({
    "stopping": "Productos vendidos en {purchase_days} días distintos o más que "
                "llevan sin venderse más del doble de su intervalo habitual, al menos "
                "{days_without} días y menos de 12 meses (D83).",
    "usual_interval": "La mediana de los días entre sus ventas. Varias ventas del mismo día "
                      "cuentan como una.",
    "days_without": "Días desde su última venta hasta el último día con ventas de la empresa. "
                    "Las anulaciones y devoluciones no son ventas.",
    "net_sales": "Sus ventas netas (D34) de los 12 meses que terminan el día de su última venta.",
}, purchase_days=lapsing.MIN_PURCHASE_DAYS, days_without=lapsing.MIN_DAYS_WITHOUT)


class StoppingOrder(StrEnum):
    NET_SALES = "net_sales"
    NAME = "name"
    USUAL_INTERVAL = "usual_interval"
    SALE_DAYS = "sale_days"
    LAST_SALE = "last_sale"
    DAYS_WITHOUT = "days_without"


@dataclass(frozen=True, slots=True)
class StoppingProduct:
    product_ref: str
    product_name: str | None
    sale_days: int
    usual_interval_days: Decimal
    last_sale: date
    days_without: int
    net_sales: Decimal


@dataclass(frozen=True, slots=True)
class StoppingPage:
    last_day: date | None           # Hasta dónde se cuentan los días; None si no hay ventas.
    total: int                      # Todos los que cumplen la regla, no solo los de la página.
    items: list[StoppingProduct]
    next_cursor: str | None


def products(session: Session, *, access: CompanyAccess, currency: str,
             place: Place = EVERYWHERE, limit: int = 20, after: str | None = None,
             order: StoppingOrder = StoppingOrder.NET_SALES,
             direction: Direction | None = None) -> StoppingPage:
    """Los productos que se están parando, por páginas: sin elegir, de más a menos ventas
    netas. Los empates van por código (T55)."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return StoppingPage(None, 0, [], None)
    last_day = covered.last_day
    _, lines = lines_in_period(session, access, covered.first_day, last_day, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.product_ref.is_not(None))
    stopped = lapsing.stopped(lines, session=session, access=access, key=SalesLine.product_ref,
                              types=UNIT_TYPES, last_day=last_day)
    names = ranked_names(lines.where(SalesLine.line_type.in_(UNIT_TYPES)))     # D35.
    query = (select(stopped, names.c.name)
             .outerjoin(names, (names.c.ref == stopped.c.ref) & (names.c.position == 1)))

    value, type_ = {
        StoppingOrder.NET_SALES: (stopped.c.net, "number"),
        StoppingOrder.NAME: (func.lower(names.c.name), "text"),
        StoppingOrder.USUAL_INTERVAL: (stopped.c.usual, "number"),
        StoppingOrder.SALE_DAYS: (stopped.c.purchase_days, "number"),
        StoppingOrder.LAST_SALE: (stopped.c.last, "date"),
        StoppingOrder.DAYS_WITHOUT: (stopped.c.days_without, "number"),
    }[order]
    if direction is None:
        direction = Direction.ASC if order is StoppingOrder.NAME else Direction.DESC
    rows, next_cursor = sorted_page(
        session, query, value=value, key=stopped.c.ref, type_=type_, direction=direction,
        limit=limit, after=after,
        kind=repr(("stopping", currency, place, last_day, order.value)))
    return StoppingPage(
        last_day=last_day, total=rows[0].total if rows else 0,
        items=[StoppingProduct(r.ref, r.name, r.purchase_days, r.usual, r.last, r.days_without,
                               r.net) for r in rows],
        next_cursor=next_cursor)
