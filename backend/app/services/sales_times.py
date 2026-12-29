"""Qué días y a qué horas se vende (IMPROVEMENTS.md, mejora 18; D81).

- Ventas netas (D1) y pedidos (D24) por día de la semana y hora, en la zona de la empresa, y
  su media por día de calendario: se divide entre los lunes, martes… que tiene el periodo
  dentro de los datos, vendieran o no.
- Un pedido cuenta una vez, en el momento de su primera venta.
- El modelo no guarda si el archivo traía la hora. Una línea no la tiene si cae justo a las
  00:00 en la zona de su carga, que es como se guarda una fecha sin hora (IMPORT_FORMAT §2.2).
  Las horas salen solo de las líneas que la tienen.
- Sin filtro de lugar se lee de los tramos de 15 minutos (etapa E): todo lo de un tramo cae en
  la misma hora. Un tramo de medianoche sin hora se reconoce por su primera línea.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Date, Integer, Time, cast, distinct, extract, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import ImportBatch, SalesBucket, SalesDocument, SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, share
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, check_period
from app.services.places import EVERYWHERE, Place

# Cuántas franjas se destacan por arriba y por abajo.
HIGHLIGHTS = 3

DEFINITIONS = texts({
    "figures": "Ventas netas y pedidos (documentos distintos con alguna venta), por el día y "
               "la hora de la venta en la zona horaria de la empresa. Un pedido cuenta una vez, a "
               "la hora de su primera venta.",
    "average": "La media es por día de calendario: el total de los lunes entre todos los lunes del "
               "periodo que tienen datos, también los que no vendieron nada. Los días anteriores "
               "al primero con ventas y posteriores al último no cuentan.",
    "hours": "Una venta guardada justo a las 00:00 se toma como venta sin hora, que es como queda "
             "cuando el archivo solo trae la fecha. Las horas salen solo de las ventas que la "
             "tienen; los días de la semana, de todas.",
    "clock": "La hora es la del reloj de la tienda. El día que se adelanta hay una hora que no "
             "existe y el día que se atrasa una se repite: los totales no cambian.",
    "open": "«Cuándo se vende menos» solo mira el horario habitual de cada día de la semana: de la "
            "primera a la última hora con ventas en al menos la mitad de esos días del periodo.",
})


@dataclass(frozen=True, slots=True)
class Figures:
    net_sales: Decimal
    orders: int | None              # None: alguna venta no tiene documento.
    avg_net_sales: Decimal | None   # None: el periodo no tiene ningún día así.
    avg_orders: Decimal | None


@dataclass(frozen=True, slots=True)
class Weekday(Figures):
    weekday: int                    # 0 = lunes.
    days: int                       # Cuántos tiene el periodo dentro de los datos.


@dataclass(frozen=True, slots=True)
class Cell(Figures):
    weekday: int
    hour: int


@dataclass(frozen=True, slots=True)
class Slot:
    weekday: int
    hour: int | None                # None: el día entero, cuando no hay horas.
    value: Decimal


@dataclass(frozen=True, slots=True)
class Ranking:
    best: list[Slot]
    worst: list[Slot]


@dataclass(frozen=True, slots=True)
class Highlights:
    net_sales: Ranking
    orders: Ranking | None


@dataclass(frozen=True, slots=True)
class CurrencyTimes:
    currency: str
    net_sales: Decimal
    orders: int | None
    has_hours: bool
    timed_share_pct: Decimal | None     # Qué parte de las ventas netas trae la hora.
    days: list[Weekday]
    hours: list[int]                    # De la primera con ventas a la última, seguidas.
    cells: list[Cell]
    highlights: Highlights


@dataclass(frozen=True, slots=True)
class SalesTimes:
    date_from: date
    date_to: date
    timezone: str
    by_currency: list[CurrencyTimes]


def sales_times(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
                place: Place = EVERYWHERE) -> SalesTimes:
    check_period(date_from, date_to)
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    zone = covered.timezone
    if covered.first_day is None:
        return SalesTimes(date_from, date_to, zone, [])
    days = _weekday_counts(max(date_from, covered.first_day), min(date_to, covered.last_day))
    read = _from_lines if place else _from_buckets
    amounts, orders, without_document = read(session, access, date_from, date_to, place)
    by_currency = [
        _currency(currency, days, amounts[currency], orders.get(currency, []),
                  currency not in without_document)
        for currency in sorted(amounts)]
    return SalesTimes(date_from, date_to, zone, by_currency)


def _slot_of(moment, zone: str):
    """Día de la semana (0 = lunes) y hora de un instante en la zona de la empresa."""
    local = func.timezone(zone, moment)
    return ((cast(extract("isodow", local), Integer) - 1).label("weekday"),
            cast(extract("hour", local), Integer).label("hour"),
            cast(local, Date).label("day"))


def _placed(rows, zone: str):
    """De filas (currency, batch, at, first_at…): el día y la hora de `at`, y si `first_at` trae
    hora, es decir, si no es la medianoche de la zona en la que se leyó su archivo. Se convierte
    después de agrupar: hacerlo línea a línea cuesta diez veces más."""
    file_zone = func.coalesce(ImportBatch.profile_snapshot["timezone"].astext, zone)
    timed = (cast(func.timezone(file_zone, rows.c.first_at), Time) != time()).label("timed")
    return (select(rows.c.currency, *_slot_of(rows.c.at, zone), timed)
            .join_from(rows, ImportBatch, ImportBatch.id == rows.c.batch))


def _grouped(session: Session, rows, *values):
    """{moneda: [(día, hora, con hora, cifras…)]} a partir de una consulta con esas columnas."""
    inner = rows.subquery()
    keys = (inner.c.currency, inner.c.weekday, inner.c.hour, inner.c.timed)
    result = defaultdict(list)
    for currency, *row in session.execute(select(*keys, *(value(inner) for value in values)).group_by(*keys)):
        result[currency].append(row)
    return result


def _read(session: Session, zone: str, net, documents):
    """Importes y pedidos por franja. `net`: (currency, batch, at, first_at, amount);
    `documents`: (currency, document, batch, at, first_at), una o varias filas por pedido."""
    net = net.subquery()
    amounts = _grouped(session, _placed(net, zone).add_columns(net.c.amount),
                       lambda rows: func.sum(rows.c.amount),
                       # En cuántos días distintos se vendió: para saber qué horas son habituales.
                       lambda rows: func.count(distinct(rows.c.day)).filter(rows.c.amount > 0))
    documents = documents.subquery()
    first = (select(documents).ext(distinct_on(documents.c.currency, documents.c.document))
             .order_by(documents.c.currency, documents.c.document, documents.c.first_at)
             .subquery())
    return amounts, _grouped(session, _placed(first, zone), lambda rows: func.count())


def _from_lines(session: Session, access: CompanyAccess, date_from: date, date_to: date,
                place: Place):
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    moment, batch = SalesLine.transaction_date, SalesLine.import_batch_id
    sales = lines.where(SalesLine.line_type == LineType.SALE)
    net = (lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
           .with_only_columns(SalesLine.currency, batch.label("batch"), moment.label("at"),
                              moment.label("first_at"), func.sum(SalesLine.amount).label("amount"))
           .group_by(SalesLine.currency, batch, moment))
    documents = (sales.where(SalesLine.document_id.is_not(None))
                 .with_only_columns(SalesLine.currency, SalesLine.document_id.label("document"),
                                    batch.label("batch"), func.min(moment).label("at"),
                                    func.min(moment).label("first_at"))
                 .group_by(SalesLine.currency, SalesLine.document_id, batch))
    without = set(session.scalars(sales.where(SalesLine.document_id.is_(None))
                                  .with_only_columns(SalesLine.currency).distinct()))
    return *_read(session, tz.key, net, documents), without


def _from_buckets(session: Session, access: CompanyAccess, date_from: date, date_to: date,
                  place: Place):
    tz = indicators._company_timezone(session, access)

    def of(table):
        query = indicators._counted(table, access)
        return indicators._in_period(query, table, tz, date_from, date_to)

    def columns(table):
        return (table.import_batch_id.label("batch"), table.bucket_start.label("at"),
                SalesBucket.first_transaction_at.label("first_at"))

    buckets = of(SalesBucket)
    net = (buckets.where(SalesBucket.net_line_count > 0)
           .with_only_columns(SalesBucket.currency, *columns(SalesBucket),
                              SalesBucket.net_amount.label("amount")))
    documents = (of(SalesDocument)
                 .join(SalesBucket, (SalesBucket.import_batch_id == SalesDocument.import_batch_id)
                       & (SalesBucket.currency == SalesDocument.currency)
                       & (SalesBucket.bucket_start == SalesDocument.bucket_start))
                 .with_only_columns(SalesDocument.currency,
                                    SalesDocument.document_id.label("document"),
                                    *columns(SalesDocument)))
    without = set(session.scalars(buckets.where(SalesBucket.sales_without_document > 0)
                                  .with_only_columns(SalesBucket.currency).distinct()))
    return *_read(session, tz.key, net, documents), without


def _weekday_counts(first: date, last: date) -> list[int]:
    counts = [0] * 7
    for offset in range((last - first).days + 1):
        counts[(first + timedelta(days=offset)).weekday()] += 1
    return counts


def _average(total, days: int) -> Decimal | None:
    return None if days == 0 else (Decimal(total) / days).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _figures(net: Decimal, orders: int, days: int, counted: bool) -> dict:
    return {"net_sales": net, "orders": orders if counted else None,
            "avg_net_sales": _average(net, days),
            "avg_orders": _average(orders, days) if counted else None}


def _currency(currency: str, days: list[int], amounts: list, orders: list,
              counted: bool) -> CurrencyTimes:
    zero = Decimal("0")
    day_net, day_orders = [zero] * 7, [0] * 7
    cell_net, cell_orders = defaultdict(lambda: zero), defaultdict(int)
    timed_net, hours, usual = zero, set(), defaultdict(list)
    for weekday, hour, timed, amount, sold_days in amounts:
        day_net[weekday] += amount
        if timed:
            cell_net[weekday, hour] += amount
            timed_net += amount
            hours.add(hour)
            if sold_days and sold_days * 2 >= days[weekday]:
                usual[weekday].append(hour)
    for weekday, hour, timed, n in orders:
        day_orders[weekday] += n
        if timed:
            cell_orders[weekday, hour] += n
            hours.add(hour)
    hours = list(range(min(hours), max(hours) + 1)) if hours else []
    total = sum(day_net, zero)
    weekdays = [Weekday(weekday=d, days=days[d], **_figures(day_net[d], day_orders[d], days[d],
                                                            counted)) for d in range(7)]
    cells = [Cell(weekday=d, hour=h,
                  **_figures(cell_net[d, h], cell_orders[d, h], days[d], counted))
             for d in range(7) for h in hours]
    slots = ([(c.weekday, c.hour, c) for c in cells] if hours
             else [(d.weekday, None, d) for d in weekdays])
    opened = {(d, h) for d, found in usual.items() for h in range(min(found), max(found) + 1)}
    return CurrencyTimes(
        currency=currency, net_sales=total, orders=sum(day_orders) if counted else None,
        has_hours=bool(hours),
        timed_share_pct=share(timed_net, total) if hours else (None if total <= 0 else Decimal("0.0")),
        days=weekdays, hours=hours, cells=cells,
        highlights=Highlights(_ranking(slots, "avg_net_sales", opened),
                              _ranking(slots, "avg_orders", opened) if counted else None))


def _ranking(slots: list, measure: str, opened: set) -> Ranking:
    """Las franjas con más y con menos, entre las que tienen alguna venta; las vacías se ven en la
    tabla. Con pocas, se parten por la mitad para que ninguna salga en las dos listas. Las de menos,
    solo del horario habitual (D134): una venta suelta de madrugada no es una hora floja."""
    active = [Slot(weekday, hour, getattr(f, measure)) for weekday, hour, f in slots
              if f.orders or f.net_sales > 0]     # Solo devoluciones no es vender.
    active = [s for s in active if s.value is not None]
    best = sorted(active, key=lambda s: (-s.value, s.weekday, s.hour or 0))
    top = min(HIGHLIGHTS, (len(best) + 1) // 2)
    rest = sorted((s for s in best[top:] if s.hour is None or (s.weekday, s.hour) in opened), key=lambda s: (s.value, s.weekday, s.hour or 0))
    return Ranking(best[:top], rest[:HIGHLIGHTS])
