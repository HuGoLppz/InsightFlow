"""Distribución del valor y la actividad de los clientes (InsightFlow.md §7.4, D50 y D51).

Parte de los clientes que entran en el RFM (D28 y D29) de un periodo y una
moneda, con sus mismas medidas:

- valor: los clientes, de más a menos ventas netas, en 10 grupos iguales, con la
  parte de las ventas netas de cada uno;
- actividad: cuántos clientes hay en cada tramo de pedidos y de días desde la
  última compra.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.services import rfm
from app.services.access import CompanyAccess
from app.services.places import EVERYWHERE, Place
from app.services.rfm import CustomerRfm

TENTHS = 10
# D51: primer y último valor de cada tramo; None, sin límite.
ORDER_BANDS = ((1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, None))
RECENCY_BANDS = ((0, 30), (31, 60), (61, 90), (91, 180), (181, 365), (366, None))

DEFINITIONS = texts({
    "value": "Los clientes del RFM (D28), de más a menos ventas netas, en 10 grupos con el mismo "
             "número de clientes; si no es múltiplo de 10, los primeros tienen uno más. De cada "
             "grupo, su parte de las ventas netas de estos clientes (D50).",
    "orders": "Clientes del RFM según sus pedidos en el periodo: documentos distintos con alguna "
              "venta (D51).",
    "recency": "Clientes del RFM según los días desde su última venta hasta el último día del "
               "periodo (D51).",
})


@dataclass(frozen=True, slots=True)
class Tenth:
    number: int                     # 1 es el de los clientes con más ventas netas.
    customers: int
    min: Decimal
    max: Decimal
    net_sales: Decimal
    net_sales_share_pct: Decimal
    cumulative_share_pct: Decimal   # La parte de este grupo y de los anteriores.


@dataclass(frozen=True, slots=True)
class Band:
    min: int
    max: int | None                 # None: sin límite.
    customers: int
    share_pct: Decimal
    net_sales: Decimal
    net_sales_share_pct: Decimal


@dataclass(frozen=True, slots=True)
class Distribution:
    value: list[Tenth] = field(default_factory=list)
    value_reason: str | None = None     # Por qué no hay décimas partes.
    orders: list[Band] = field(default_factory=list)
    recency: list[Band] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class DistributionResult:
    currency: str
    available: bool
    reason: str | None                  # Por qué no hay distribución.
    customers: int
    distribution: Distribution


def distribution(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
                 date_to: date, place: Place = EVERYWHERE) -> DistributionResult:
    """La distribución de los clientes del RFM de un periodo y una moneda."""
    block = rfm.currency_block(session, access=access, currency=currency, date_from=date_from,
                               date_to=date_to, place=place)
    if block is None or not block.available:
        reason = block.reason if block else rfm.no_sales_reason(currency)
        return DistributionResult(currency, False, reason, 0, Distribution())
    customers = rfm.customers(session, access=access, currency=currency, date_from=date_from,
                              date_to=date_to, limit=None, place=place).items
    return DistributionResult(currency, True, None, len(customers), distribute(customers))


def distribute(customers: Sequence[CustomerRfm]) -> Distribution:
    """El reparto de unos clientes, ya con sus medidas del RFM."""
    enough = len(customers) >= TENTHS
    return Distribution(
        value=_tenths(customers) if enough else [],
        value_reason=None if enough else _(
            "hacen falta al menos {tenths} clientes para repartirlos en {tenths} grupos; en el "
            "periodo hay {customers}", tenths=TENTHS, customers=len(customers)),
        orders=_bands(customers, ORDER_BANDS, lambda c: c.frequency),
        recency=_bands(customers, RECENCY_BANDS, lambda c: c.recency_days))


def _tenths(customers: Sequence[CustomerRfm]) -> list[Tenth]:
    ranked = sorted(customers, key=lambda c: (-c.monetary, c.customer_ref))
    total = _net(ranked)
    size, extra = divmod(len(ranked), TENTHS)
    tenths, start, accumulated = [], 0, Decimal(0)
    for number in range(1, TENTHS + 1):
        end = start + size + (number <= extra)
        members = ranked[start:end]
        net = _net(members)
        accumulated += net
        tenths.append(Tenth(number, len(members), members[-1].monetary, members[0].monetary, net,
                            _pct(net, total), _pct(accumulated, total)))
        start = end
    return tenths


def _bands(customers: Sequence[CustomerRfm], bands: Sequence[tuple[int, int | None]],
           measure: Callable[[CustomerRfm], int]) -> list[Band]:
    total = _net(customers)
    result = []
    for low, high in bands:
        members = [c for c in customers
                   if measure(c) >= low and (high is None or measure(c) <= high)]
        net = _net(members)
        result.append(Band(low, high, len(members),
                           _pct(Decimal(len(members)), Decimal(len(customers))), net,
                           _pct(net, total)))
    return result


def _net(customers: Sequence[CustomerRfm]) -> Decimal:
    return sum((c.monetary for c in customers), Decimal(0))


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    # Sin clientes no hay total: todos los tramos van a 0.
    return (part * 100 / whole if whole else Decimal(0)).quantize(Decimal("0.1"), ROUND_HALF_UP)
