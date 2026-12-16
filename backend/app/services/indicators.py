"""Indicadores del panel general (InsightFlow.md §7.1, decisiones D1 y D24).

Solo cuentan las cargas confirmadas (D23). Los periodos se leen en la zona
horaria de la empresa, y los importes de monedas distintas nunca se suman: cada
indicador de importe va por moneda.

No se recorren las líneas: se leen los totales precalculados por tramos de 15
minutos UTC (sales_buckets y sales_documents, etapa E, tarea E2), que la base de
datos mantiene al insertar o borrar líneas. Un día local de cualquier zona
horaria actual es una suma exacta de tramos, así que las cifras son las mismas
que sumando las líneas; con más datos, la consulta no crece con las líneas sino
con los tramos (como mucho 96 por día y moneda).

Un indicador que no se puede calcular de forma fiable con los datos que hay se
devuelve como no disponible, con el motivo, en lugar de con un número dudoso.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, Company, ImportBatch, SalesBucket, SalesDocument
from app.services.access import CompanyAccess, Permission
from app.services.imports.canonical import LineType

# Tramos de los totales precalculados (migración c62714b8d6fa).
BUCKET_SECONDS = 15 * 60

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
    first = session.scalar(_counted(SalesBucket, access).with_only_columns(
        func.min(SalesBucket.first_transaction_at)))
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
    local = func.timezone(tz.key, SalesBucket.bucket_start)       # Hora local, sin zona.
    bucket = cast(func.date_trunc(granularity.value, local), Date)
    rows = session.execute(
        _in_period(_counted(SalesBucket, access), SalesBucket, tz, date_from, date_to)
        .where(SalesBucket.net_line_count > 0)
        .with_only_columns(SalesBucket.currency, bucket, func.sum(SalesBucket.net_amount))
        .group_by(SalesBucket.currency, bucket)).all()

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
    totals = session.execute(
        _in_period(_counted(SalesBucket, access), SalesBucket, tz, date_from, date_to)
        .with_only_columns(SalesBucket.currency,
                           func.sum(SalesBucket.net_amount),
                           func.sum(SalesBucket.sales_without_document),
                           func.sum(SalesBucket.units),
                           func.sum(SalesBucket.unit_lines_without_quantity))
        .group_by(SalesBucket.currency)
        .order_by(SalesBucket.currency)).all()
    # Un documento cuenta una vez aunque tenga ventas en varios tramos o cargas.
    orders = dict(session.execute(
        _in_period(_counted(SalesDocument, access), SalesDocument, tz, date_from, date_to)
        .with_only_columns(SalesDocument.currency,
                           func.count(SalesDocument.document_id.distinct()))
        .group_by(SalesDocument.currency)).all())
    return PeriodIndicators(date_from, date_to, [
        _block(currency, net, orders.get(currency, 0), int(without_document), units,
               int(without_quantity))
        for currency, net, without_document, units, without_quantity in totals])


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


def _counted(table, access: CompanyAccess) -> Select:
    """Totales de la empresa del acceso que cuentan: los de cargas confirmadas (D23)."""
    access.require(Permission.VIEW)
    return (select(table)
            .join(ImportBatch, (ImportBatch.id == table.import_batch_id)
                  & (ImportBatch.company_id == table.company_id))
            .where(table.company_id == access.company_id,
                   ImportBatch.status == BatchStatus.CONFIRMED))


def _in_period(query, table, tz: ZoneInfo, date_from: date, date_to: date):
    start, end = _start_of(date_from, tz), _start_of(date_to + timedelta(days=1), tz)
    for moment in (start, end):
        if int(moment.timestamp()) % BUCKET_SECONDS:
            raise ValueError(
                f"en {moment:%d/%m/%Y} la zona horaria {tz.key} tenía un desfase que no es "
                "múltiplo de 15 minutos: no se pueden calcular indicadores de esas fechas")
    return query.where(table.bucket_start >= start, table.bucket_start < end)


def _start_of(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def _company_timezone(session: Session, access: CompanyAccess) -> ZoneInfo:
    return ZoneInfo(session.get(Company, access.company_id).timezone)


def _check_period(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise ValueError(f"el final del periodo ({date_to:%d/%m/%Y}) es anterior a su inicio "
                         f"({date_from:%d/%m/%Y})")
