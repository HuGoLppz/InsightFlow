"""Indicadores del panel general (InsightFlow.md §7.1, decisiones D1 y D24).

Todos parten de counted_sales_lines: solo cuentan las cargas confirmadas (D23).
Los periodos se leen en la zona horaria de la empresa, y los importes de monedas
distintas nunca se suman: cada indicador de importe va por moneda.

Un indicador que no se puede calcular de forma fiable con los datos que hay se
devuelve como no disponible, con el motivo, en lugar de con un número dudoso.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func
from sqlalchemy.orm import Session

from app.models import Company, SalesLine
from app.services.access import CompanyAccess
from app.services.imports.canonical import LineType
from app.services.sales import counted_sales_lines

# D1: lo que cuenta como ventas netas de producto.
NET_SALES_TYPES = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN, LineType.DISCOUNT)
# D24: unidades netas de lo vendido.
UNIT_TYPES = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN)

# §7.1: «cada indicador debe mostrar su definición». La API los devuelve con los datos.
DEFINITIONS = {
    "net_sales": "Ventas + anulaciones + devoluciones + descuentos (D1). No incluye envíos, "
                 "comisiones, ajustes financieros ni movimientos de inventario.",
    "orders": "Documentos distintos con al menos una línea de venta. No disponible si alguna "
              "venta del periodo no tiene número de documento.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. No disponible si alguna de "
             "esas líneas no tiene cantidad.",
    "average_order_value": "Ventas netas entre pedidos.",
    "evolution": "Ventas netas por día, semana (de lunes a domingo) o mes, en la zona horaria "
                 "de la empresa.",
    "comparison": "El periodo inmediatamente anterior, de la misma duración. Solo si los datos "
                  "de la empresa lo cubren entero.",
}


class Granularity(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


@dataclass(frozen=True, slots=True)
class Indicator:
    value: Decimal | int | None
    available: bool = True
    reason: str | None = None       # Por qué no está disponible.

    @staticmethod
    def unavailable(reason: str) -> Indicator:
        return Indicator(value=None, available=False, reason=reason)


@dataclass(frozen=True, slots=True)
class CurrencyIndicators:
    currency: str
    net_sales: Indicator
    orders: Indicator
    units: Indicator
    average_order_value: Indicator


@dataclass(frozen=True, slots=True)
class PeriodIndicators:
    date_from: date
    date_to: date
    by_currency: list[CurrencyIndicators]


@dataclass(frozen=True, slots=True)
class IndicatorSummary:
    timezone: str
    current: PeriodIndicators
    previous: PeriodIndicators | None
    comparison_unavailable_reason: str | None


@dataclass(frozen=True, slots=True)
class EvolutionSeries:
    currency: str
    points: list[tuple[date, Decimal]]     # (inicio del periodo, ventas netas)


def summary(session: Session, *, access: CompanyAccess, date_from: date,
            date_to: date) -> IndicatorSummary:
    """Indicadores de un periodo, de `date_from` a `date_to` incluidos, y del anterior."""
    _check_period(date_from, date_to)
    tz = _company_timezone(session, access)
    current = _period(session, access, tz, date_from, date_to)

    length = date_to - date_from + timedelta(days=1)
    prev_from, prev_to = date_from - length, date_from - timedelta(days=1)
    first = session.scalar(counted_sales_lines(access).with_only_columns(
        func.min(SalesLine.transaction_date)))
    if first is None:
        return IndicatorSummary(tz.key, current, None, "no hay datos confirmados")
    if first > _start_of(prev_from, tz):
        first_day = first.astimezone(tz).strftime("%d/%m/%Y")
        return IndicatorSummary(
            tz.key, current, None,
            f"los datos empiezan el {first_day}: no cubren el periodo anterior "
            f"({prev_from:%d/%m/%Y} - {prev_to:%d/%m/%Y}) completo")
    return IndicatorSummary(tz.key, current, _period(session, access, tz, prev_from, prev_to), None)


def evolution(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
              granularity: Granularity) -> list[EvolutionSeries]:
    """Ventas netas por periodo y moneda. Los periodos sin ventas aparecen con 0."""
    _check_period(date_from, date_to)
    tz = _company_timezone(session, access)
    local = func.timezone(tz.key, SalesLine.transaction_date)     # Hora local, sin zona.
    bucket = cast(func.date_trunc(granularity.value, local), Date)
    rows = session.execute(
        _in_period(counted_sales_lines(access), tz, date_from, date_to)
        .where(SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(SalesLine.currency, bucket, func.sum(SalesLine.amount))
        .group_by(SalesLine.currency, bucket)).all()

    totals: dict[str, dict[date, Decimal]] = {}
    for currency, start, amount in rows:
        totals.setdefault(currency, {})[start] = amount
    buckets = period_starts(date_from, date_to, granularity)
    return [EvolutionSeries(currency, [(b, totals[currency].get(b, Decimal("0"))) for b in buckets])
            for currency in sorted(totals)]


def period_starts(date_from: date, date_to: date, granularity: Granularity) -> list[date]:
    """Inicio de cada día, semana (lunes) o mes que toca el periodo."""
    if granularity is Granularity.DAY:
        current, step = date_from, None
    elif granularity is Granularity.WEEK:
        current, step = date_from - timedelta(days=date_from.weekday()), None
    else:
        current, step = date_from.replace(day=1), "month"
    starts = []
    while current <= date_to:
        starts.append(current)
        if step == "month":
            current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
        else:
            current += timedelta(days=7 if granularity is Granularity.WEEK else 1)
    return starts


# --- Detalles -------------------------------------------------------------------

def _period(session: Session, access: CompanyAccess, tz: ZoneInfo, date_from: date,
            date_to: date) -> PeriodIndicators:
    sale = SalesLine.line_type == LineType.SALE
    units = SalesLine.line_type.in_(UNIT_TYPES)
    rows = session.execute(
        _in_period(counted_sales_lines(access), tz, date_from, date_to)
        .with_only_columns(
            SalesLine.currency,
            func.coalesce(func.sum(SalesLine.amount)
                          .filter(SalesLine.line_type.in_(NET_SALES_TYPES)), 0),
            func.count(SalesLine.document_id.distinct()).filter(sale),
            func.count().filter(sale & SalesLine.document_id.is_(None)),
            func.coalesce(func.sum(SalesLine.quantity).filter(units), 0),
            func.count().filter(units & SalesLine.quantity.is_(None)))
        .group_by(SalesLine.currency)
        .order_by(SalesLine.currency)).all()
    return PeriodIndicators(date_from, date_to, [_block(*row) for row in rows])


def _block(currency: str, net: Decimal, orders: int, sales_without_document: int,
           units: Decimal, lines_without_quantity: int) -> CurrencyIndicators:
    if sales_without_document:
        orders_ind = Indicator.unavailable(
            f"{sales_without_document} ventas no tienen número de documento: no se pueden "
            "contar los pedidos de forma fiable")
        average = Indicator.unavailable("depende del número de pedidos, que no está disponible")
    elif orders == 0:
        orders_ind = Indicator(0)
        average = Indicator.unavailable("no hay pedidos en el periodo")
    else:
        orders_ind = Indicator(orders)
        average = Indicator((Decimal(net) / orders).quantize(Decimal("0.01")))
    units_ind = (Indicator.unavailable(f"{lines_without_quantity} ventas, anulaciones o "
                                       "devoluciones no tienen cantidad")
                 if lines_without_quantity else Indicator(units))
    return CurrencyIndicators(currency, Indicator(net), orders_ind, units_ind, average)


def _in_period(query, tz: ZoneInfo, date_from: date, date_to: date):
    return query.where(SalesLine.transaction_date >= _start_of(date_from, tz),
                       SalesLine.transaction_date < _start_of(date_to + timedelta(days=1), tz))


def _start_of(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def _company_timezone(session: Session, access: CompanyAccess) -> ZoneInfo:
    return ZoneInfo(session.get(Company, access.company_id).timezone)


def _check_period(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise ValueError(f"el final del periodo ({date_to:%d/%m/%Y}) es anterior a su inicio "
                         f"({date_from:%d/%m/%Y})")
