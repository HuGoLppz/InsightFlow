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

Los totales no distinguen el lugar: con filtro por país, región (D67), tienda, canal o
vendedor (D80) sí se recorren las líneas, con el mismo resultado.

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

from app.i18n import _, _n, day, number, texts
from app.models import (BatchStatus, Company, ImportBatch, SalesBucket, SalesDocument,
                        SalesLine)
from app.services.access import CompanyAccess, Permission
from app.services.imports.canonical import LineType
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines

# Tramos de los totales precalculados (migración c62714b8d6fa).
BUCKET_SECONDS = 15 * 60

# Los periodos que se pueden pedir. Un día más allá, los límites del calendario de Python
# desbordan al sumar o restar; la importación tampoco admite los años 1 y 9999 (T39).
FIRST_DAY, LAST_DAY = date(2, 1, 1), date(9998, 12, 31)

# D1: lo que cuenta como ventas netas de producto.
NET_SALES_TYPES = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN, LineType.DISCOUNT)
# D24: unidades netas de lo vendido.
UNIT_TYPES = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN)

# §7.1: «cada indicador debe mostrar su definición». La API los devuelve con los datos.
DEFINITIONS = texts({
    "net_sales": "Ventas + anulaciones + devoluciones + descuentos. No incluye envíos, "
                 "comisiones, ajustes financieros ni movimientos de inventario.",
    "orders": "Documentos distintos con al menos una línea de venta. No disponible si alguna "
              "venta del periodo no tiene número de documento.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. No disponible si alguna de "
             "esas líneas no tiene cantidad.",
    "average_order_value": "Ventas netas entre pedidos.",
    "evolution": "Ventas netas por día, semana o mes, en la zona horaria de la empresa. La "
                 "semana empieza el día elegido en «Ajustes»: el lunes, si no se cambia.",
    "comparison": "El periodo inmediatamente anterior, de la misma duración. Solo si los datos "
                  "de la empresa lo cubren entero.",
    "comparison_year": "Las mismas fechas un año antes; el 29 de febrero pasa al 28. Solo si "
                       "los datos de la empresa las cubren enteras.",
    "comparison_custom": "Las fechas que se eligen. Solo si los datos de la empresa las cubren "
                         "enteras. Si no duran lo mismo, se comparan los totales tal cual.",
    "change": "(actual − anterior) / anterior × 100. No disponible si el valor anterior es 0 o "
              "negativo.",
})


class Comparison(StrEnum):
    """Con qué se compara un periodo: el inmediatamente anterior (D24) o el mismo del año
    anterior (D74), o las fechas que se elijan (D86)."""
    PREVIOUS = "previous"
    YEAR = "year"
    CUSTOM = "custom"


# Cómo se nombra en los motivos el periodo con el que se compara.
_COMPARED_WITH = texts({Comparison.PREVIOUS: "el periodo anterior",
                        Comparison.YEAR: "el mismo periodo del año anterior",
                        Comparison.CUSTOM: "el periodo elegido"})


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
class CurrencyChanges:
    """Variación en % de cada indicador frente al periodo con el que se compara (D26)."""
    currency: str
    net_sales: Indicator
    orders: Indicator
    units: Indicator
    average_order_value: Indicator


@dataclass(frozen=True, slots=True)
class IndicatorSummary:
    timezone: str
    current: PeriodIndicators
    previous: PeriodIndicators | None
    comparison_unavailable_reason: str | None
    # Una por moneda del periodo actual, en su orden. Vacía si no hay comparación.
    changes: list[CurrencyChanges] | None = None
    # Aviso cuando los dos periodos comparados no duran lo mismo (D86).
    length_warning: str | None = None


@dataclass(frozen=True, slots=True)
class OtherPeriod:
    """El periodo con el que se compara. Sin fechas si no se puede, con el motivo."""
    date_from: date | None
    date_to: date | None
    unavailable_reason: str | None
    length_warning: str | None      # Si los dos periodos no duran lo mismo (D86).


@dataclass(frozen=True, slots=True)
class Coverage:
    """Primer y último día con ventas netas confirmadas, en la zona de la empresa (D27)."""
    timezone: str
    first_day: date | None
    last_day: date | None


@dataclass(frozen=True, slots=True)
class EvolutionSeries:
    currency: str
    points: list[tuple[date, Decimal]]     # (inicio del periodo, ventas netas)


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE, compare: Comparison = Comparison.PREVIOUS,
            compare_from: date | None = None,
            compare_to: date | None = None) -> IndicatorSummary:
    """Indicadores de un periodo, de `date_from` a `date_to` incluidos, y de aquel con el que
    se compara. `compare_from` y `compare_to` solo valen con `Comparison.CUSTOM`."""
    check_period(date_from, date_to)
    if compare is Comparison.CUSTOM:
        if compare_from is None or compare_to is None:
            raise ValueError(_("para comparar con otras fechas hacen falta las dos fechas"))
        check_period(compare_from, compare_to)
    tz = _company_timezone(session, access)
    current = _period(session, access, tz, date_from, date_to, place)

    other = other_period(session, access=access, date_from=date_from, date_to=date_to,
                         compare=compare, compare_from=compare_from, compare_to=compare_to)
    if other.date_from is None:
        return IndicatorSummary(tz.key, current, None, other.unavailable_reason)
    previous = _period(session, access, tz, other.date_from, other.date_to, place)
    return IndicatorSummary(tz.key, current, previous, None,
                            _changes(current, previous, _COMPARED_WITH[compare]),
                            other.length_warning)


def other_period(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
                 compare: Comparison, compare_from: date | None = None,
                 compare_to: date | None = None) -> OtherPeriod:
    """El periodo con el que se compara, o por qué no lo hay (D26, D74, D75 y D86)."""
    check_period(date_from, date_to)
    if compare is Comparison.CUSTOM:
        if compare_from is None or compare_to is None:
            raise ValueError(_("para comparar con otras fechas hacen falta las dos fechas"))
        check_period(compare_from, compare_to)
    tz = _company_timezone(session, access)

    def without(reason: str) -> OtherPeriod:
        return OtherPeriod(None, None, reason, None)

    first = session.scalar(_counted(SalesBucket, access).with_only_columns(
        func.min(SalesBucket.first_transaction_at)))
    if first is None:
        return without(_("no hay datos confirmados"))
    other = ((compare_from, compare_to) if compare is Comparison.CUSTOM
             else _compared_period(date_from, date_to, compare))
    if other is None:
        return without(_("el periodo es demasiado largo o antiguo para compararlo"))
    prev_from, prev_to = other
    # D75: basta con que los datos empiecen el primer día del otro periodo, a cualquier hora.
    first_day = first.astimezone(tz).date()
    if first_day > prev_from:
        return without(
            _("los datos empiezan el {first_day} y no cubren entero {compared} ({start} – {end})",
              first_day=day(first_day), compared=_COMPARED_WITH[compare], start=day(prev_from),
              end=day(prev_to)))
    # El periodo anterior y el del año anterior quedan antes del elegido; unas fechas libres
    # pueden pasar del último día con datos, y entonces tampoco los cubren enteros (D86).
    if compare is Comparison.CUSTOM:
        last_day = session.scalar(_counted(SalesBucket, access).with_only_columns(
            func.max(SalesBucket.bucket_start))).astimezone(tz).date()
        if last_day < prev_to:
            return without(
                _("los datos llegan hasta el {last_day} y no cubren entero {compared} ({start} – {end})",
                  last_day=day(last_day), compared=_COMPARED_WITH[compare], start=day(prev_from),
                  end=day(prev_to)))
    return OtherPeriod(prev_from, prev_to, None,
                       _length_warning(date_from, date_to, prev_from, prev_to))


def _length_warning(date_from: date, date_to: date, prev_from: date,
                    prev_to: date) -> str | None:
    days, before = (date_to - date_from).days + 1, (prev_to - prev_from).days + 1
    if days == before:
        return None
    return _n("Los dos periodos no duran lo mismo: {n} día frente a {before}. La variación compara "
              "los totales tal cual.",
              "Los dos periodos no duran lo mismo: {n} días frente a {before}. La variación compara "
              "los totales tal cual.", days, before=number(before))


def _compared_period(date_from: date, date_to: date,
                     compare: Comparison) -> tuple[date, date] | None:
    """El otro periodo, o None si empezaría antes del primer día que se puede pedir."""
    if compare is Comparison.YEAR:
        if date_from.year <= FIRST_DAY.year:
            return None
        return year_before(date_from), year_before(date_to)
    length = date_to - date_from + timedelta(days=1)
    if length > date_from - FIRST_DAY:
        return None
    return date_from - length, date_from - timedelta(days=1)


def year_before(day: date) -> date:
    if (day.month, day.day) == (2, 29):
        day = day.replace(day=28)
    return day.replace(year=day.year - 1)


def coverage(session: Session, *, access: CompanyAccess) -> Coverage:
    """Entre qué días hay ventas netas (D1) confirmadas: el panel empieza por ahí (D27).

    Un tramo de 15 minutos cae entero dentro de un día local, así que el día de
    su inicio es el de sus líneas.
    """
    tz = _company_timezone(session, access)
    first, last = session.execute(
        _counted(SalesBucket, access).where(SalesBucket.net_line_count > 0)
        .with_only_columns(func.min(SalesBucket.bucket_start),
                           func.max(SalesBucket.bucket_start))).one()
    if first is None:
        return Coverage(tz.key, None, None)
    return Coverage(tz.key, first.astimezone(tz).date(), last.astimezone(tz).date())


def coverage_by_currency(session: Session, *,
                         access: CompanyAccess) -> dict[str, tuple[date, date]]:
    """Primer y último día con ventas netas confirmadas de cada moneda."""
    tz = _company_timezone(session, access)
    rows = session.execute(
        _counted(SalesBucket, access).where(SalesBucket.net_line_count > 0)
        .with_only_columns(SalesBucket.currency, func.min(SalesBucket.bucket_start),
                           func.max(SalesBucket.bucket_start))
        .group_by(SalesBucket.currency)).all()
    return {currency: (first.astimezone(tz).date(), last.astimezone(tz).date())
            for currency, first, last in rows}


def first_day_in(session: Session, *, access: CompanyAccess, currency: str) -> date | None:
    """Primer día con alguna línea confirmada en la moneda, de cualquier tipo. Sale de los
    totales: recorrer las líneas tarda mucho más."""
    tz = _company_timezone(session, access)
    first = session.scalar(_counted(SalesBucket, access)
                           .where(SalesBucket.currency == currency)
                           .with_only_columns(func.min(SalesBucket.first_transaction_at)))
    return None if first is None else first.astimezone(tz).date()


def evolution(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
              granularity: Granularity, place: Place = EVERYWHERE) -> list[EvolutionSeries]:
    """Ventas netas por periodo y moneda. Los periodos sin ventas aparecen con 0."""
    check_period(date_from, date_to)
    tz = _company_timezone(session, access)
    if place:
        source, moment, amount = SalesLine, SalesLine.transaction_date, SalesLine.amount
        query = _lines_of(access, place, tz, date_from, date_to).where(
            SalesLine.line_type.in_(NET_SALES_TYPES))
    else:
        source, moment, amount = SalesBucket, SalesBucket.bucket_start, SalesBucket.net_amount
        query = (_in_period(_counted(SalesBucket, access), SalesBucket, tz, date_from, date_to)
                 .where(SalesBucket.net_line_count > 0))
    local = func.timezone(tz.key, moment)                         # Hora local, sin zona.
    week_start = week_start_of(session, access)
    bucket = bucket_start(granularity, local, week_start)
    rows = session.execute(query.with_only_columns(source.currency, bucket, func.sum(amount))
                           .group_by(source.currency, bucket)).all()

    totals: dict[str, dict[date, Decimal]] = {}
    for currency, start, amount in rows:
        totals.setdefault(currency, {})[start] = amount
    buckets = period_starts(date_from, date_to, granularity, week_start)
    return [EvolutionSeries(currency, [(b, totals[currency].get(b, Decimal("0"))) for b in buckets])
            for currency in sorted(totals)]


def week_start_of(session: Session, access: CompanyAccess) -> int:
    """El día en que empieza la semana de la empresa (D114); 0 = lunes."""
    return session.get(Company, access.company_id).week_start


def bucket_start(granularity: Granularity, local, week_start: int = 0):
    """En SQL, el primer día del día, la semana o el mes de una hora local."""
    if granularity is Granularity.WEEK and week_start:
        # date_trunc empieza la semana en lunes: se atrasa, se trunca y se devuelve.
        shift = timedelta(days=week_start)
        return cast(func.date_trunc("week", local - shift) + shift, Date)
    return cast(func.date_trunc(granularity.value, local), Date)


def period_starts(date_from: date, date_to: date, granularity: Granularity,
                  week_start: int = 0) -> list[date]:
    """Inicio de cada día, semana o mes que toca el periodo."""
    if granularity is Granularity.DAY:
        current, step = date_from, None
    elif granularity is Granularity.WEEK:
        current, step = date_from - timedelta(days=(date_from.weekday() - week_start) % 7), None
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

_INDICATORS = ("net_sales", "orders", "units", "average_order_value")


def _changes(current: PeriodIndicators, previous: PeriodIndicators,
             compared_with: str) -> list[CurrencyChanges]:
    before = {block.currency: block for block in previous.by_currency}
    changes = []
    for block in current.by_currency:
        prev = before.get(block.currency)
        if prev is None:
            missing = Indicator.unavailable(
                _("no hay datos en {currency} en {compared}", currency=block.currency,
                  compared=compared_with))
            changes.append(CurrencyChanges(block.currency, *[missing] * len(_INDICATORS)))
        else:
            changes.append(CurrencyChanges(block.currency, *[
                _change(getattr(block, name), getattr(prev, name), compared_with)
                for name in _INDICATORS]))
    return changes


def _change(now: Indicator, before: Indicator, compared_with: str) -> Indicator:
    """D26: sin redondear; se redondea al mostrar."""
    if not (now.available and before.available):
        return Indicator.unavailable(_("el indicador no está disponible en alguno de los dos periodos"))
    if before.value == 0:
        return Indicator.unavailable(_("{compared} es 0: no se puede calcular un porcentaje",
                                       compared=compared_with))
    if before.value < 0:
        return Indicator.unavailable(_("{compared} es negativo: el porcentaje engañaría",
                                       compared=compared_with))
    return Indicator((Decimal(now.value) - Decimal(before.value)) / Decimal(before.value) * 100)

def _period(session: Session, access: CompanyAccess, tz: ZoneInfo, date_from: date,
            date_to: date, place: Place) -> PeriodIndicators:
    if place:
        return _period_from_lines(session, access, tz, date_from, date_to, place)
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


def _period_from_lines(session: Session, access: CompanyAccess, tz: ZoneInfo, date_from: date,
                       date_to: date, place: Place) -> PeriodIndicators:
    """Lo mismo que `_period`, sumando las líneas de un lugar."""
    return PeriodIndicators(date_from, date_to,
                            of_lines(session, _lines_of(access, place, tz, date_from, date_to)))


def of_lines(session: Session, lines: Select) -> list[CurrencyIndicators]:
    """Los indicadores de cada moneda de una consulta de líneas (`counted_sales_lines`)."""
    is_sale = SalesLine.line_type == LineType.SALE
    is_unit = SalesLine.line_type.in_(UNIT_TYPES)
    rows = session.execute(
        lines.with_only_columns(
            SalesLine.currency,
            func.coalesce(func.sum(SalesLine.amount)
                          .filter(SalesLine.line_type.in_(NET_SALES_TYPES)), 0),
            func.count(SalesLine.document_id.distinct()).filter(is_sale),
            func.count().filter(is_sale, SalesLine.document_id.is_(None)),
            func.coalesce(func.sum(SalesLine.quantity).filter(is_unit), 0),
            func.count().filter(is_unit, SalesLine.quantity.is_(None)))
        .group_by(SalesLine.currency).order_by(SalesLine.currency)).all()
    return [_block(*row) for row in rows]


def without_sales(currency: str) -> CurrencyIndicators:
    """Los de una moneda sin ninguna línea: todo a 0."""
    return _block(currency, Decimal("0"), 0, 0, Decimal("0"), 0)


def _lines_of(access: CompanyAccess, place: Place, tz: ZoneInfo, date_from: date,
              date_to: date) -> Select:
    return place.limit(counted_sales_lines(access)).where(
        SalesLine.transaction_date >= _start_of(date_from, tz),
        SalesLine.transaction_date < _start_of(date_to + timedelta(days=1), tz))


def _block(currency: str, net: Decimal, orders: int, sales_without_document: int,
           units: Decimal, lines_without_quantity: int) -> CurrencyIndicators:
    if sales_without_document:
        orders_ind = Indicator.unavailable(
            _n("{n} venta no tiene número de documento: no se pueden contar los pedidos de forma fiable",
               "{n} ventas no tienen número de documento: no se pueden contar los pedidos de forma "
               "fiable", sales_without_document))
        average = Indicator.unavailable(_("depende del número de pedidos, que no está disponible"))
    elif orders == 0:
        orders_ind = Indicator(0)
        average = Indicator.unavailable(_("no hay pedidos en el periodo"))
    else:
        orders_ind = Indicator(orders)
        average = Indicator((Decimal(net) / orders).quantize(Decimal("0.01")))
    units_ind = (Indicator.unavailable(_n("{n} venta, anulación o devolución no tiene cantidad",
                                          "{n} ventas, anulaciones o devoluciones no tienen cantidad",
                                          lines_without_quantity))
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
                _("en {date} la zona horaria {timezone} tenía un desfase que no es múltiplo de "
                  "15 minutos: no se pueden calcular indicadores de esas fechas",
                  date=day(moment), timezone=tz.key))
    return query.where(table.bucket_start >= start, table.bucket_start < end)


def _start_of(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def _company_timezone(session: Session, access: CompanyAccess) -> ZoneInfo:
    return ZoneInfo(session.get(Company, access.company_id).timezone)


def check_period(date_from: date, date_to: date) -> None:
    """Que el periodo tenga sentido. Todos los análisis pasan por aquí antes de calcular."""
    if date_to < date_from:
        raise ValueError(_("el final del periodo ({end}) es anterior a su inicio ({start})",
                           end=day(date_to), start=day(date_from)))
    if date_from < FIRST_DAY or date_to > LAST_DAY:
        raise ValueError(_("el periodo tiene que estar entre los años 0002 y 9998"))
