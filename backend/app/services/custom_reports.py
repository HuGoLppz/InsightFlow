"""Informes a medida (D99): agrupar las ventas por una o dos cosas y elegir las cifras.

La lista de agrupaciones y de cifras es cerrada: de la petición solo llegan sus claves, nunca
SQL ni nombres de columna. Cada cifra se calcula con las mismas reglas que su pantalla:

- ventas netas (D1), pedidos, unidades e importe medio, como el panel: el total de un informe
  es el del panel;
- por producto o categoría, los descuentos no son de ninguno (D34): van en su propia fila;
- margen y coste, como en D79; impuestos, como en D101; devoluciones y descuentos, como en D78;
- lo que no se puede sumar (pedidos, clientes, importe medio, porcentajes) no se suma: el total
  se calcula aparte, con las mismas líneas sin agrupar;
- las monedas, aparte (D24);
- comparado con otro periodo, cada fila lleva sus cifras de entonces y la diferencia (D120).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum

from psycopg.errors import QueryCanceled
from sqlalchemy import Date, case, cast, func, literal, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.i18n import N_, _, day as day_text, month
from app.models import SalesLine
from app.services import margins, products
from app.services.access import CompanyAccess, Permission
from app.services.analysis import (lines_in_period, more_work_memory, most_frequent_forms)
from app.services.compare import Compare, percent
from app.services.imports.canonical import LineType
from app.services.imports.countries import country_name
from app.services.indicators import (NET_SALES_TYPES, UNIT_TYPES, Comparison, Granularity,
                                     OtherPeriod, bucket_start, period_starts, week_start_of,
                                     year_before)
from app.services.places import EVERYWHERE, NO_COUNTRY, Dimension, Place, country_key, text_key

MAX_ROWS = 10_000           # Filas de un informe, por moneda.
MAX_GROUPS = 200_000        # Con más combinaciones no se calcula.
MAX_FIGURES = 10
MAX_POINTS = 1000           # Del gráfico.
PAGE_SIZE = 50
TIMEOUT_MS = 20_000

TOO_SLOW = N_("El informe tarda demasiado en calcularse: acorta el periodo o quita una agrupación.")
TOO_MANY = N_("El informe tendría demasiadas filas: acorta el periodo, quita una agrupación o pon "
            "un filtro.")
_ZERO = Decimal("0")
CHANGE = "change_"          # «change_net_sales» ordena por su diferencia con el otro periodo.


class FigureKind(StrEnum):
    AMOUNT = "amount"
    NUMBER = "number"
    PERCENT = "percent"
    DATE = "date"


_TIME = ("day", "week", "month", "quarter", "year")

# Agrupación -> (nombre, nombre de lo que no la tiene).
GROUPS: dict[str, tuple[str, str]] = {
    "day": (N_("Día"), ""), "week": (N_("Semana"), ""), "month": (N_("Mes"), ""),
    "quarter": (N_("Trimestre"), ""), "year": (N_("Año"), ""),
    "product": (N_("Producto"), N_("Sin producto")), "category": (N_("Categoría"), N_("Sin categoría")),
    "brand": (N_("Marca"), N_("Sin marca")), "supplier": (N_("Proveedor"), N_("Sin proveedor")),
    "country": (N_("País"), N_("Sin país")), "region": (N_("Región"), N_("Sin región")),
    "store": (N_("Tienda"), N_("Sin tienda")), "channel": (N_("Canal"), N_("Sin canal")),
    "seller": (N_("Vendedor"), N_("Sin vendedor")),
    "payment_method": (N_("Forma de pago"), N_("Sin forma de pago")),
    "customer": (N_("Cliente"), N_("Sin cliente")),
}
_TEXT_COLUMNS = {"category": SalesLine.product_category,
                 **{d.value: d.column for d in Dimension}}
_PRODUCT_LIKE = ("product", "category")


@dataclass(frozen=True, slots=True)
class Figure:
    label: str
    kind: FigureKind
    definition: str
    # Agrupaciones con las que no tiene sentido, y por qué (para la pantalla).
    without: tuple[str, ...] = ()
    why: str = ""
    needs_costs: bool = False


_NOT_OF_A_PRODUCT = N_("un pedido lleva varios productos y sus líneas se repartirían")

FIGURES: dict[str, Figure] = {
    "net_sales": Figure(N_("Ventas netas"), FigureKind.AMOUNT,
                        N_("Ventas + anulaciones + devoluciones + descuentos, como en el panel.")),
    "orders": Figure(N_("Pedidos"), FigureKind.NUMBER,
                     N_("Documentos distintos con al menos una venta. Sin dato si alguna venta no "
                     "tiene número de documento.")),
    "units": Figure(N_("Unidades"), FigureKind.NUMBER,
                    N_("Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de "
                    "esas líneas no tiene cantidad.")),
    "average_order_value": Figure(N_("Importe medio"), FigureKind.AMOUNT,
                                  N_("Ventas netas entre pedidos."), _PRODUCT_LIKE,
                                  _NOT_OF_A_PRODUCT),
    "returns": Figure(N_("Devoluciones"), FigureKind.AMOUNT, N_("Importe de las devoluciones.")),
    "cancellations": Figure(N_("Anulaciones"), FigureKind.AMOUNT, N_("Importe de las anulaciones.")),
    "discounts": Figure(N_("Descuentos"), FigureKind.AMOUNT,
                        N_("Descuentos que vienen en su propia línea, como un vale."), _PRODUCT_LIKE,
                        N_("los descuentos en su propia línea no son de ningún producto")),
    "customers": Figure(N_("Clientes"), FigureKind.NUMBER,
                        N_("Clientes identificados con al menos una venta."), ("customer",),
                        N_("cada fila ya es un cliente")),
    "products": Figure(N_("Productos"), FigureKind.NUMBER,
                       N_("Códigos de producto distintos con al menos una venta."), ("product",),
                       N_("cada fila ya es un producto")),
    "cost": Figure(N_("Coste"), FigureKind.AMOUNT,
                   N_("Coste de las ventas con coste. Sin dato donde no hay margen."),
                   needs_costs=True),
    "costed_net": Figure(N_("Ventas con coste"), FigureKind.AMOUNT,
                         N_("Ventas netas de las líneas que traen su coste."), needs_costs=True),
    "margin": Figure(N_("Margen"), FigureKind.AMOUNT, margins.DEFINITION, needs_costs=True),
    "margin_pct": Figure(N_("Margen (%)"), FigureKind.PERCENT,
                         N_("Margen entre las ventas con coste × 100."), needs_costs=True),
    "tax_base": Figure(N_("Base de impuestos"), FigureKind.AMOUNT,
                       N_("Ventas netas de las líneas de las que se sabe el impuesto.")),
    "tax": Figure(N_("Impuesto"), FigureKind.AMOUNT, N_("El impuesto de esas mismas líneas.")),
    "untaxed": Figure(N_("Ventas sin impuesto indicado"), FigureKind.AMOUNT,
                      N_("Ventas netas de las líneas sin impuesto. No son ventas al 0 %.")),
    "last_sale": Figure(N_("Última venta"), FigureKind.DATE,
                        N_("El día de la venta más reciente del periodo.")),
}


# El error, una frase entera por cada cifra y agrupación que no casan.
_CLASHES = {
    ("average_order_value", "product"): N_(
        "«Importe medio» no se puede ver por producto: un pedido lleva varios productos y sus "
        "líneas se repartirían"),
    ("average_order_value", "category"): N_(
        "«Importe medio» no se puede ver por categoría: un pedido lleva varios productos y sus "
        "líneas se repartirían"),
    ("discounts", "product"): N_(
        "«Descuentos» no se puede ver por producto: los descuentos en su propia línea no son de "
        "ningún producto"),
    ("discounts", "category"): N_(
        "«Descuentos» no se puede ver por categoría: los descuentos en su propia línea no son de "
        "ningún producto"),
    ("customers", "customer"): N_("«Clientes» no se puede ver por cliente: cada fila ya es un cliente"),
    ("products", "product"): N_("«Productos» no se puede ver por producto: cada fila ya es un producto"),
}


@dataclass(frozen=True, slots=True)
class Template:
    id: str
    name: str
    description: str
    groups: tuple[str, ...]
    figures: tuple[str, ...]
    sort: str
    direction: str
    period: str = "last12m"
    rows: int | None = None


TEMPLATES = (
    Template("sales_by_month", N_("Ventas por mes"), N_("Cuánto vendes cada mes, en cuántos pedidos y "
             "de cuánto."), ("month",),
             ("net_sales", "orders", "average_order_value", "units"), "month", "asc"),
    Template("products", N_("Productos y su margen"), N_("Lo que más vende y lo que deja cada producto."),
             ("product",), ("net_sales", "units", "margin", "margin_pct"), "net_sales", "desc",
             rows=100),
    Template("customers", N_("Mejores clientes"), N_("Quién compra más y cuándo compró por última vez."),
             ("customer",), ("net_sales", "orders", "average_order_value", "last_sale"),
             "net_sales", "desc", rows=100),
    Template("stores", N_("Ventas por tienda y mes"), N_("Cómo va cada tienda, mes a mes."),
             ("store", "month"), ("net_sales", "orders", "units"), "store", "asc"),
    Template("suppliers", N_("Ventas por proveedor"), N_("Cuánto vendes de cada proveedor."),
             ("supplier",), ("net_sales", "units", "margin", "margin_pct"), "net_sales", "desc"),
    Template("taxes", N_("Impuestos por mes"), N_("Base e impuesto de cada mes, para la gestoría."),
             ("month",), ("tax_base", "tax", "untaxed", "net_sales"), "month", "asc"),
    Template("slow", N_("Productos que hace tiempo que no se venden"),
             N_("Los primeros son los que llevan más sin venderse."), ("product",),
             ("last_sale", "units", "net_sales"), "last_sale", "asc", period="all", rows=100),
    Template("countries", N_("Ventas por país"), N_("Cuánto vendes en cada país y a cuántos clientes."),
             ("country",), ("net_sales", "orders", "customers"), "net_sales", "desc"),
)


@dataclass(frozen=True, slots=True)
class Definition:
    """Qué pide un informe. ValueError, con el motivo, si no tiene sentido."""
    groups: tuple[str, ...]
    figures: tuple[str, ...]
    sort: str | None = None
    direction: str | None = None
    rows: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.groups) <= 2:
            raise ValueError(_("un informe se agrupa por una o dos cosas"))
        if any(group not in GROUPS for group in self.groups):
            raise ValueError(_("una de las agrupaciones no existe"))
        if len(set(self.groups)) != len(self.groups):
            raise ValueError(_("no se puede agrupar dos veces por lo mismo"))
        if sum(group in _TIME for group in self.groups) > 1:
            raise ValueError(_("no se pueden combinar dos agrupaciones de tiempo, como día y mes"))
        if not 1 <= len(self.figures) <= MAX_FIGURES or len(set(self.figures)) != len(self.figures):
            raise ValueError(_("un informe lleva de 1 a {max} columnas de cifras, sin repetir",
                               max=MAX_FIGURES))
        for figure_id in self.figures:
            figure = FIGURES.get(figure_id)
            if figure is None:
                raise ValueError(_("una de las columnas no existe"))
            clash = next((group for group in self.groups if group in figure.without), None)
            if clash:
                raise ValueError(_(_CLASHES[figure_id, clash]))
        if self.sort is not None and self.sort not in (
                *self.groups, *self.figures, *(CHANGE + f for f in self.compared_figures)):
            raise ValueError(_("solo se puede ordenar por una columna del informe"))
        if self.direction not in (None, "asc", "desc"):
            raise ValueError(_("el orden es ascendente o descendente"))
        if self.rows is not None and not 1 <= self.rows <= MAX_ROWS:
            raise ValueError(_("las filas van de 1 a {max}", max=MAX_ROWS))

    @property
    def compared_figures(self) -> tuple[str, ...]:
        """Las que se comparan con otro periodo (D120): todas menos las fechas."""
        return tuple(f for f in self.figures if FIGURES[f].kind is not FigureKind.DATE)


@dataclass(frozen=True, slots=True)
class Cell:
    key: str | None
    label: str
    code: str | None = None     # El código del producto.
    compared_with: str | None = None    # Un día o un mes: con cuál del otro periodo (D120).


@dataclass(frozen=True, slots=True)
class Differences:
    """Las cifras del otro periodo y cuánto han cambiado (D120). Sin dato donde falte alguno."""
    previous: dict[str, object]
    change: dict[str, object]
    change_pct: dict[str, Decimal | None]


@dataclass(frozen=True, slots=True)
class Row:
    groups: list[Cell]
    values: dict[str, object]
    differences: Differences | None = None


@dataclass(frozen=True, slots=True)
class Chart:
    figure: str
    points: list[tuple[date, object]]


@dataclass(frozen=True, slots=True)
class CurrencyReport:
    currency: str
    rows: list[Row]
    total: dict[str, object]
    total_rows: int             # Cuántos grupos hay.
    shown_rows: int             # Cuántos entran en el informe, con su límite.
    chart: Chart | None
    total_differences: Differences | None = None


@dataclass(frozen=True, slots=True)
class Report:
    timezone: str
    date_from: date
    date_to: date
    definition: Definition
    by_currency: list[CurrencyReport]
    comparison: OtherPeriod | None = None


def has_costs(session: Session, access: CompanyAccess) -> bool:
    return margins.has_costs(session, access)


def run(session: Session, *, access: CompanyAccess, definition: Definition, date_from: date,
        date_to: date, place: Place = EVERYWHERE, offset: int = 0,
        page_size: int | None = PAGE_SIZE, compare: Compare | None = None) -> Report:
    """El informe. Con `page_size`, solo una página de filas; sin él, todas (para el archivo).
    Con `compare`, cada fila lleva también sus cifras de otro periodo (D120)."""
    access.require(Permission.VIEW)
    if (any(FIGURES[f].needs_costs for f in definition.figures)
            and not margins.has_costs(session, access)):
        raise ValueError(_("tus ventas no traen el coste: no se puede ver el margen ni el coste"))
    try:
        session.execute(select(func.set_config("statement_timeout", str(TIMEOUT_MS), True)))
        more_work_memory(session)
        _more_processes(session)
        report = _run(session, access, definition, date_from, date_to, place, offset, page_size,
                      compare)
        session.execute(select(func.set_config("statement_timeout", "0", True)))
    except OperationalError as exc:
        if not isinstance(exc.orig, QueryCanceled):
            raise
        session.rollback()
        raise ValueError(_(TOO_SLOW)) from None
    return report


def _more_processes(session: Session) -> None:
    """Que PostgreSQL reparta la lectura entre varios procesos también cuando cree que no
    compensa: con estas sumas tarda la mitad o menos. Solo hasta el final de la transacción."""
    for name, value in (("parallel_setup_cost", "0"), ("parallel_tuple_cost", "0.001"),
                        ("min_parallel_table_scan_size", "0"), ("max_parallel_workers_per_gather", "4")):
        session.execute(select(func.set_config(name, value, True)))


def _run(session, access, definition, date_from, date_to, place, offset, page_size,
         compare) -> Report:
    now = _read(session, access, definition, date_from, date_to, place)
    other = compare.period(session, access, date_from, date_to) if compare else None
    week_start = week_start_of(session, access)
    before = pairs = None
    if other and other.date_from is not None:
        before = _read(session, access, definition, other.date_from, other.date_to, place)
        pairs = _pairs(definition, compare.kind, week_start, (date_from, date_to),
                       (other.date_from, other.date_to))
        # Cada cosa se llama como en este periodo y, si solo está en el otro, como en ese.
        for group, names in before.names.items():
            now.names[group] = names | now.names[group]

    by_currency: dict[str, list[Row]] = {}
    for row, data in now.found.values():
        by_currency.setdefault(row[0], []).append(Row(
            _cells(definition.groups, row, now.names), _values(definition.figures, data)))
    totals = {currency: (_values(definition.figures, data), None)
              for currency, data in now.totals.items()}
    if before:
        by_currency = _with_differences(definition, now, before, pairs)
        totals = {currency: _compared(definition, now.totals.get(currency), before.totals.get(currency))
                  for currency in now.totals | before.totals}
    charts = _charts(definition, now.found.values(), week_start, date_from, date_to)

    result = []
    for currency in sorted(by_currency):
        rows = _sorted(by_currency[currency], definition)
        kept = rows[:definition.rows or MAX_ROWS]
        page = kept if page_size is None else kept[offset:offset + page_size]
        total, differences = totals[currency]
        result.append(CurrencyReport(currency, page, total, len(rows), len(kept),
                                     charts.get(currency), differences))
    return Report(now.timezone, date_from, date_to, definition, result, other)


# --- Comparar con otro periodo (D120) ---------------------------------------------

def _nothing() -> dict:
    """Lo que se lee de un grupo que no tiene ninguna línea en el periodo."""
    return dict.fromkeys(
        ("net", "without_doc", "units", "without_quantity", "returns", "cancellations", "discounts",
         "tax_base", "tax", "costed_net", "cost", "costed_lines", *_DISTINCT), _ZERO) | {
             "last_sale": None}


def _compared(definition, now: dict | None, before: dict | None) -> tuple[dict, Differences]:
    values = _values(definition.figures, _nothing() if now is None else now)
    old = _values(definition.compared_figures, _nothing() if before is None else before)
    change, percents = {}, {}
    for figure, previous in old.items():
        known = previous is not None and values[figure] is not None
        change[figure] = values[figure] - previous if known else None
        percents[figure] = (percent(values[figure], previous) if known
                            and FIGURES[figure].kind is not FigureKind.PERCENT else None)
    return values, Differences(old, change, percents)


def _with_differences(definition, now: _Read, before: _Read, pairs) -> dict[str, list[Row]]:
    """Las filas de los dos periodos, juntas por lo que agrupan."""
    column = next((_time_column(definition.groups, i) for i, group in enumerate(definition.groups)
                   if group in _TIME), None)
    # Lo del otro periodo, con la fecha de su pareja. Lo que no tiene, con la suya y aparte.
    old, alone = {}, []
    for row, data in before.found.values():
        if column is None:
            old[row] = data
        elif row[column] in pairs:
            old[(*row[:column], pairs[row[column]], *row[column + 1:])] = data
        else:
            alone.append((row, data))
    starts = {start: previous for previous, start in (pairs or {}).items()}

    def cells(row, *, own: bool = False) -> list[Cell]:
        found = _cells(definition.groups, row, now.names)
        if column is None:
            return found
        previous = row[column] if own else starts.get(row[column])
        return [cell if group not in _TIME else replace(
                    cell, key=f"previous:{cell.key}" if own else cell.key,
                    compared_with=previous and time_label(group, previous))
                for cell, group in zip(found, definition.groups)]

    by_currency: dict[str, list[Row]] = {}
    current = dict(now.found.values())
    for row in current | old:
        by_currency.setdefault(row[0], []).append(
            Row(cells(row), *_compared(definition, current.get(row), old.get(row))))
    for row, data in alone:
        by_currency.setdefault(row[0], []).append(
            Row(cells(row, own=True), *_compared(definition, None, data)))
    return by_currency


def _time_column(groups, position: int) -> int:
    """En qué lugar de la clave de una fila está la fecha de esa agrupación."""
    widths = {"country": 2, "region": 3, "product": 2, "category": 2}
    return 1 + sum(widths.get(group, 1) for group in groups[:position])


def _pairs(definition, kind: Comparison, week_start: int, now, before) -> dict[date, date] | None:
    group = next((g for g in definition.groups if g in _TIME), None)
    if group is None:
        return None
    return paired_starts(group, kind, _starts(group, *now, week_start), _starts(group, *before, week_start))


def paired_starts(group: str, kind: Comparison, now: list[date],
                  before: list[date]) -> dict[date, date]:
    """Con qué día, mes… de este periodo va cada uno del otro. Con el año anterior, con el de la
    misma fecha; en los demás casos, y siempre por semanas, por su orden."""
    if kind is not Comparison.YEAR or group == "week":
        return dict(zip(before, now))
    known = set(before)
    return {year_before(start): start for start in now
            if (start.month, start.day) != (2, 29) and year_before(start) in known}


@dataclass(frozen=True, slots=True)
class _Read:
    """Lo leído de un periodo: cada grupo con sus sumas, el total de cada moneda y los nombres."""
    timezone: str
    found: dict[tuple, tuple[tuple, dict]]
    totals: dict[str, dict]
    names: dict[str, dict]


def _read(session, access, definition, date_from, date_to, place) -> _Read:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
    local = func.timezone(tz.key, SalesLine.transaction_date)
    week_start = week_start_of(session, access)
    keys = [column for group in definition.groups
            for column in _key_columns(group, local, week_start)]
    keys = [column.label(f"k{i}") for i, column in enumerate(keys)]
    # Solo lo que piden las columnas elegidas: contar pedidos o clientes distintos cuesta varias
    # veces más que sumar.
    needed = {name for figure in definition.figures for name in _NEEDS[figure]} | {"net"}
    sums = [column for name, column in _sums(local).items() if name in needed]

    grouped = session.execute(
        lines.with_only_columns(SalesLine.currency, *keys, *sums)
        .group_by(SalesLine.currency, *keys).limit(MAX_GROUPS + 1)).all()
    if len(grouped) > MAX_GROUPS:
        raise ValueError(_(TOO_MANY))
    # Con decenas de miles de filas, leerlas por posición ahorra medio segundo.
    width = 1 + len(keys)       # La moneda y las claves; después, las sumas.
    columns = [column.name for column in sums]
    found = {tuple(row[:width]): (tuple(row[:width]), dict(zip(columns, row[width:])))
             for row in grouped}
    # Lo que se suma, en el total es la suma de las filas: no hace falta leer otra vez.
    totals: dict[str, dict] = {}
    for (currency, *_rest), data in found.values():
        total = totals.setdefault(currency, {})
        for name in columns:
            _add(total, name, data[name])
    for name in needed & set(_DISTINCT):
        for key, count in _distinct(session, lines, keys, _DISTINCT[name]).items():
            found[key][1][name] = count
        for (currency,), count in _distinct(session, lines, [], _DISTINCT[name]).items():
            totals[currency][name] = count

    return _Read(tz.key, found, totals, _names(session, lines, definition.groups))


def _add(total: dict, name: str, value) -> None:
    if name != "last_sale":
        total[name] = total[name] + value if name in total else value
    elif value is not None and (total.get(name) is None or value > total[name]):
        total[name] = value


def _distinct(session, lines, keys, column) -> dict[tuple, int]:
    """Cuántos valores distintos con alguna venta hay en cada grupo. En dos pasos, primero sin
    repetidos y después contando, para que PostgreSQL lo reparta entre varios procesos:
    `count(distinct …)` obliga a ordenar todas las líneas en uno solo."""
    once = (lines.where(SalesLine.line_type == LineType.SALE)
            .with_only_columns(SalesLine.currency, *keys, column.label("x"))
            .group_by(SalesLine.currency, *keys, column).subquery())
    by = [once.c.currency, *(once.c[k.name] for k in keys)]
    return {tuple(row[:-1]): row[-1] for row in session.execute(
        select(*by, func.count(once.c.x)).group_by(*by))}


def _key_columns(group: str, local, week_start: int) -> list:
    """Las columnas por las que se agrupa en SQL."""
    if group in ("day", "week", "month"):
        return [bucket_start(Granularity(group), local, week_start)]
    if group in ("quarter", "year"):
        return [cast(func.date_trunc(group, local), Date)]
    if group == "customer":
        return [SalesLine.customer_ref]
    if group == "country":
        return [SalesLine.country_code, _country_label()]
    if group == "region":
        return [SalesLine.country_code, _country_label(), text_key(SalesLine.region)]
    is_discount = SalesLine.line_type == LineType.DISCOUNT
    if group == "product":
        return [is_discount, case((~is_discount, SalesLine.product_ref))]
    if group == "category":
        return [is_discount, case((~is_discount, text_key(SalesLine.product_category)))]
    return [text_key(_TEXT_COLUMNS[group])]


def _country_label():
    return case((SalesLine.country_code.is_(None), SalesLine.country_label))


def _sums(local) -> dict:
    """Lo que se puede sumar (o, la última venta, comparar): el total sale de las filas."""
    kind = SalesLine.line_type
    is_sale, is_unit = kind == LineType.SALE, kind.in_(UNIT_TYPES)
    known = SalesLine.tax_amount.is_not(None)

    def total(column, *conditions):
        return func.coalesce(func.sum(column).filter(*conditions), literal(_ZERO))

    columns = (
        func.sum(SalesLine.amount).label("net"),
        func.count().filter(is_sale, SalesLine.document_id.is_(None)).label("without_doc"),
        total(SalesLine.quantity, is_unit).label("units"),
        func.count().filter(is_unit, SalesLine.quantity.is_(None)).label("without_quantity"),
        (-total(SalesLine.amount, kind == LineType.RETURN)).label("returns"),
        (-total(SalesLine.amount, kind == LineType.CANCELLATION)).label("cancellations"),
        (-total(SalesLine.amount, kind == LineType.DISCOUNT)).label("discounts"),
        total(SalesLine.amount, known).label("tax_base"),
        total(SalesLine.tax_amount, known).label("tax"),
        func.max(cast(local, Date)).filter(is_sale).label("last_sale"),
        *margins.line_columns(),
    )
    return {column.name: column for column in columns}


_MARGIN_NEEDS = ("costed_net", "cost", "costed_lines")
_FROM_MARGIN = ("cost", "margin", "margin_pct")
# Cifra -> lo que hay que leer para darla.
_NEEDS: dict[str, tuple[str, ...]] = {
    "net_sales": ("net",), "orders": ("orders", "without_doc"),
    "units": ("units", "without_quantity"),
    "average_order_value": ("orders", "without_doc"), "returns": ("returns",),
    "cancellations": ("cancellations",), "discounts": ("discounts",),
    "customers": ("customers",), "products": ("products",), "cost": _MARGIN_NEEDS,
    "costed_net": _MARGIN_NEEDS, "margin": _MARGIN_NEEDS, "margin_pct": _MARGIN_NEEDS,
    "tax_base": ("tax_base",), "tax": ("tax",), "untaxed": ("tax_base",),
    "last_sale": ("last_sale",),
}
# Lo que no se puede sumar: de qué columna se cuentan los distintos.
_DISTINCT = {"orders": SalesLine.document_id, "customers": SalesLine.customer_ref,
             "products": SalesLine.product_ref}
def _values(figures: tuple[str, ...], data: dict) -> dict[str, object]:
    """Las cifras pedidas, a partir de lo que se ha leído para ellas (`_NEEDS`)."""
    margin, values = None, {}
    for figure in figures:
        if figure in _FROM_MARGIN:
            margin = margin or margins.margin_of(data["net"], data["costed_net"], data["cost"],
                                                 data["costed_lines"])
            values[figure] = getattr(margin, figure)
        elif figure == "net_sales":
            values[figure] = data["net"]
        elif figure in ("orders", "average_order_value"):
            orders = None if data["without_doc"] else data.get("orders", 0)
            if figure == "orders":
                values[figure] = orders
            else:
                values[figure] = ((data["net"] / orders).quantize(Decimal("0.01"))
                                  if orders else None)
        elif figure == "units":
            values[figure] = None if data["without_quantity"] else data["units"]
        elif figure == "untaxed":
            values[figure] = data["net"] - data["tax_base"]
        elif figure in ("customers", "products"):
            values[figure] = data.get(figure, 0)     # Un grupo sin ninguna venta no tiene.
        else:                       # La cifra es una de las sumas.
            values[figure] = data[figure]
    return values


def _names(session, lines, groups) -> dict[str, dict]:
    """Cómo se llama cada grupo de texto: su forma más frecuente en esas líneas."""
    names: dict[str, dict] = {}
    for group in groups:
        if group == "product":
            ranked = products.ranked_names(lines.where(
                SalesLine.product_ref.is_not(None), SalesLine.line_type != LineType.DISCOUNT))
            names[group] = dict(session.execute(
                select(ranked.c.ref, ranked.c.name).where(ranked.c.position == 1)).all())
        elif group == "region":
            text = text_key(SalesLine.region)
            names[group] = most_frequent_forms(
                ((country_key(code, label), key), form, times, last)
                for code, label, key, form, times, last in session.execute(
                    lines.where(SalesLine.region.is_not(None))
                    .with_only_columns(SalesLine.country_code, _country_label(), text,
                                       SalesLine.region, func.count(),
                                       func.max(SalesLine.transaction_date))
                    .group_by(SalesLine.country_code, _country_label(), text, SalesLine.region)))
        elif group in _TEXT_COLUMNS:
            column = _TEXT_COLUMNS[group]
            text = text_key(column)
            names[group] = most_frequent_forms(session.execute(
                lines.where(column.is_not(None))
                .with_only_columns(text, column, func.count(), func.max(SalesLine.transaction_date))
                .group_by(text, column)))
    return names


def _cells(groups, row, names) -> list[Cell]:
    found, i = [], 1      # row[0] es la moneda.
    for group in groups:
        missing = _(GROUPS[group][1]) if GROUPS[group][1] else ""
        if group in _TIME:
            start = row[i]
            found.append(Cell(start.isoformat(), time_label(group, start)))
            i += 1
        elif group in ("country", "region"):
            code, label = row[i], row[i + 1]
            key = country_key(code, label)
            country = country_name(code) if code else label or _("Sin país")
            i += 2
            if group == "country":
                found.append(Cell(None if key == NO_COUNTRY else key, country))
                continue
            text = row[i]
            i += 1
            region = names[group].get((key, text)) if text is not None else missing
            found.append(Cell(f"{key}|{text or ''}", f"{region} ({country})"))
        elif group in _PRODUCT_LIKE:
            discount, key = row[i], row[i + 1]
            i += 2
            if discount:
                found.append(Cell("discounts", _("Descuentos")))
            elif key is None:
                found.append(Cell(None, missing))
            else:
                found.append(Cell(key, names[group].get(key) or key,
                                  key if group == "product" else None))
        else:
            key = row[i]
            i += 1
            name = names.get(group, {}).get(key) if group != "customer" else key
            found.append(Cell(key, missing if key is None else name or key))
    return found


def time_label(group: str, start: date) -> str:
    if group == "day":
        return day_text(start)
    if group == "week":
        return _("Semana del {day}", day=day_text(start))
    if group == "month":
        return month(start)
    if group == "quarter":
        return _("T{quarter} {year}", quarter=(start.month + 2) // 3, year=start.year)
    return str(start.year)


def _sorted(rows: list[Row], definition: Definition) -> list[Row]:
    """Por la columna pedida; sin ella, el tiempo en orden o la primera cifra de más a menos.
    Lo que no tiene dato va al final y los empates, por los nombres."""
    by = definition.sort or (definition.groups[0] if definition.groups[0] in _TIME
                             else definition.figures[0])
    direction = definition.direction or ("asc" if by in definition.groups else "desc")
    # Sin nada con lo que comparar, el orden por la diferencia es el de la propia cifra.
    figure = by.removeprefix(CHANGE)
    by_change = figure != by and any(row.differences for row in rows)

    def value(row: Row):
        return row.differences.change[figure] if by_change else row.values[figure]

    def cell_order(cell: Cell, group: str):
        if group in _TIME:
            return (False, cell.key.removeprefix("previous:"))
        return (cell.key is None, cell.label.casefold(), cell.key or "")

    rows = sorted(rows, key=lambda r: [cell_order(c, g) for c, g in zip(r.groups, definition.groups)])
    reverse = direction == "desc"
    if by in definition.groups:
        position = definition.groups.index(by)
        return sorted(rows, key=lambda r: cell_order(r.groups[position], by), reverse=reverse)
    with_value = sorted((r for r in rows if value(r) is not None), key=value, reverse=reverse)
    return with_value + [r for r in rows if value(r) is None]


def _charts(definition, found, week_start, date_from, date_to) -> dict:
    """Solo si la primera agrupación es tiempo y no hay otra: la primera cifra, periodo a
    periodo (las propias filas), con los que no tienen ventas."""
    group = definition.groups[0]
    figure = next((f for f in definition.figures if FIGURES[f].kind is not FigureKind.DATE), None)
    if group not in _TIME or len(definition.groups) > 1 or figure is None:
        return {}
    starts = _starts(group, date_from, date_to, week_start)
    if len(starts) > MAX_POINTS:
        return {}
    points: dict[str, dict] = {}
    for row, data in found:
        points.setdefault(row[0], {})[row[1]] = _values((figure,), data)[figure]
    empty = None if figure in ("average_order_value", "margin", "margin_pct", "cost") else _ZERO
    return {currency: Chart(figure, [(s, values.get(s, empty)) for s in starts])
            for currency, values in points.items()}


def _starts(group: str, date_from: date, date_to: date, week_start: int) -> list[date]:
    if group in ("day", "week", "month"):
        return period_starts(date_from, date_to, Granularity(group), week_start)
    months = 3 if group == "quarter" else 12
    start = date(date_from.year, (date_from.month - 1) // months * months + 1, 1)
    starts = []
    while start <= date_to:
        starts.append(start)
        ahead = start.month - 1 + months
        start = date(start.year + ahead // 12, ahead % 12 + 1, 1)
    return starts
