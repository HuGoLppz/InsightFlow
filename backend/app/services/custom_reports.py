"""Informes a medida (D99): agrupar las ventas por una o dos cosas y elegir las cifras.

La lista de agrupaciones y de cifras es cerrada: de la petición solo llegan sus claves, nunca
SQL ni nombres de columna. Cada cifra se calcula con las mismas reglas que su pantalla:

- ventas netas (D1), pedidos, unidades e importe medio, como el panel: el total de un informe
  es el del panel;
- por producto o categoría, los descuentos no son de ninguno (D34): van en su propia fila;
- margen y coste, como en D79; impuestos, como en D101; devoluciones y descuentos, como en D78;
- lo que no se puede sumar (pedidos, clientes, importe medio, porcentajes) no se suma: el total
  se calcula aparte, con las mismas líneas sin agrupar;
- las monedas, aparte (D24).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from psycopg.errors import QueryCanceled
from sqlalchemy import Date, case, cast, func, literal, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models import SalesLine
from app.services import margins, products
from app.services.access import CompanyAccess, Permission
from app.services.analysis import (lines_in_period, more_work_memory, most_frequent_forms)
from app.services.imports.canonical import LineType
from app.services.imports.countries import country_name
from app.services.indicators import (NET_SALES_TYPES, UNIT_TYPES, Granularity, bucket_start,
                                     period_starts, week_start_of)
from app.services.places import EVERYWHERE, NO_COUNTRY, Dimension, Place, country_key, text_key

MAX_ROWS = 10_000           # Filas de un informe, por moneda.
MAX_GROUPS = 200_000        # Con más combinaciones no se calcula.
MAX_FIGURES = 10
MAX_POINTS = 1000           # Del gráfico.
PAGE_SIZE = 50
TIMEOUT_MS = 20_000

TOO_SLOW = "El informe tarda demasiado en calcularse: acorta el periodo o quita una agrupación."
TOO_MANY = ("El informe tendría demasiadas filas: acorta el periodo, quita una agrupación o pon "
            "un filtro.")
_ZERO = Decimal("0")


class FigureKind(StrEnum):
    AMOUNT = "amount"
    NUMBER = "number"
    PERCENT = "percent"
    DATE = "date"


_TIME = ("day", "week", "month", "quarter", "year")

# Agrupación -> (nombre, nombre de lo que no la tiene).
GROUPS: dict[str, tuple[str, str]] = {
    "day": ("Día", ""), "week": ("Semana", ""), "month": ("Mes", ""),
    "quarter": ("Trimestre", ""), "year": ("Año", ""),
    "product": ("Producto", "Sin producto"), "category": ("Categoría", "Sin categoría"),
    "brand": ("Marca", "Sin marca"), "supplier": ("Proveedor", "Sin proveedor"),
    "country": ("País", "Sin país"), "region": ("Región", "Sin región"),
    "store": ("Tienda", "Sin tienda"), "channel": ("Canal", "Sin canal"),
    "seller": ("Vendedor", "Sin vendedor"),
    "payment_method": ("Forma de pago", "Sin forma de pago"),
    "customer": ("Cliente", "Sin cliente"),
}
_TEXT_COLUMNS = {"category": SalesLine.product_category,
                 **{d.value: d.column for d in Dimension}}
_PRODUCT_LIKE = ("product", "category")


@dataclass(frozen=True, slots=True)
class Figure:
    label: str
    kind: FigureKind
    definition: str
    # Agrupaciones con las que no tiene sentido, y por qué.
    without: tuple[str, ...] = ()
    why: str = ""
    needs_costs: bool = False


_NOT_OF_A_PRODUCT = "un pedido lleva varios productos y sus líneas se repartirían"

FIGURES: dict[str, Figure] = {
    "net_sales": Figure("Ventas netas", FigureKind.AMOUNT,
                        "Ventas + anulaciones + devoluciones + descuentos (D1), como en el panel."),
    "orders": Figure("Pedidos", FigureKind.NUMBER,
                     "Documentos distintos con al menos una venta. Sin dato si alguna venta no "
                     "tiene número de documento."),
    "units": Figure("Unidades", FigureKind.NUMBER,
                    "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de "
                    "esas líneas no tiene cantidad."),
    "average_order_value": Figure("Importe medio", FigureKind.AMOUNT,
                                  "Ventas netas entre pedidos.", _PRODUCT_LIKE,
                                  _NOT_OF_A_PRODUCT),
    "returns": Figure("Devoluciones", FigureKind.AMOUNT, "Importe de las devoluciones (D3)."),
    "cancellations": Figure("Anulaciones", FigureKind.AMOUNT, "Importe de las anulaciones (D3)."),
    "discounts": Figure("Descuentos", FigureKind.AMOUNT,
                        "Descuentos que vienen en su propia línea, como un vale.", _PRODUCT_LIKE,
                        "los descuentos en su propia línea no son de ningún producto"),
    "customers": Figure("Clientes", FigureKind.NUMBER,
                        "Clientes identificados con al menos una venta.", ("customer",),
                        "cada fila ya es un cliente"),
    "products": Figure("Productos", FigureKind.NUMBER,
                       "Códigos de producto distintos con al menos una venta.", ("product",),
                       "cada fila ya es un producto"),
    "cost": Figure("Coste", FigureKind.AMOUNT,
                   "Coste de las ventas con coste (D79). Sin dato donde no hay margen.",
                   needs_costs=True),
    "costed_net": Figure("Ventas con coste", FigureKind.AMOUNT,
                         "Ventas netas de las líneas que traen su coste.", needs_costs=True),
    "margin": Figure("Margen", FigureKind.AMOUNT, margins.DEFINITION, needs_costs=True),
    "margin_pct": Figure("Margen (%)", FigureKind.PERCENT,
                         "Margen entre las ventas con coste × 100.", needs_costs=True),
    "tax_base": Figure("Base de impuestos", FigureKind.AMOUNT,
                       "Ventas netas de las líneas de las que se sabe el impuesto (D101)."),
    "tax": Figure("Impuesto", FigureKind.AMOUNT, "El impuesto de esas mismas líneas (D101)."),
    "untaxed": Figure("Ventas sin impuesto indicado", FigureKind.AMOUNT,
                      "Ventas netas de las líneas sin impuesto. No son ventas al 0 % (D101)."),
    "last_sale": Figure("Última venta", FigureKind.DATE,
                        "El día de la venta más reciente del periodo."),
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
    Template("sales_by_month", "Ventas por mes", "Cuánto vendes cada mes, en cuántos pedidos y "
             "de cuánto.", ("month",),
             ("net_sales", "orders", "average_order_value", "units"), "month", "asc"),
    Template("products", "Productos y su margen", "Lo que más vende y lo que deja cada producto.",
             ("product",), ("net_sales", "units", "margin", "margin_pct"), "net_sales", "desc",
             rows=100),
    Template("customers", "Mejores clientes", "Quién compra más y cuándo compró por última vez.",
             ("customer",), ("net_sales", "orders", "average_order_value", "last_sale"),
             "net_sales", "desc", rows=100),
    Template("stores", "Ventas por tienda y mes", "Cómo va cada tienda, mes a mes.",
             ("store", "month"), ("net_sales", "orders", "units"), "store", "asc"),
    Template("suppliers", "Ventas por proveedor", "Cuánto vendes de cada proveedor.",
             ("supplier",), ("net_sales", "units", "margin", "margin_pct"), "net_sales", "desc"),
    Template("taxes", "Impuestos por mes", "Base e impuesto de cada mes, para la gestoría.",
             ("month",), ("tax_base", "tax", "untaxed", "net_sales"), "month", "asc"),
    Template("slow", "Productos que hace tiempo que no se venden",
             "Los primeros son los que llevan más sin venderse.", ("product",),
             ("last_sale", "units", "net_sales"), "last_sale", "asc", period="all", rows=100),
    Template("countries", "Ventas por país", "Cuánto vendes en cada país y a cuántos clientes.",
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
            raise ValueError("un informe se agrupa por una o dos cosas")
        if any(group not in GROUPS for group in self.groups):
            raise ValueError("una de las agrupaciones no existe")
        if len(set(self.groups)) != len(self.groups):
            raise ValueError("no se puede agrupar dos veces por lo mismo")
        if sum(group in _TIME for group in self.groups) > 1:
            raise ValueError("no se pueden combinar dos agrupaciones de tiempo, como día y mes")
        if not 1 <= len(self.figures) <= MAX_FIGURES or len(set(self.figures)) != len(self.figures):
            raise ValueError(f"un informe lleva de 1 a {MAX_FIGURES} columnas de cifras, sin repetir")
        for figure_id in self.figures:
            figure = FIGURES.get(figure_id)
            if figure is None:
                raise ValueError("una de las columnas no existe")
            clash = next((group for group in self.groups if group in figure.without), None)
            if clash:
                raise ValueError(f"«{figure.label}» no se puede ver por {GROUPS[clash][0].lower()}: "
                                 f"{figure.why}")
        if self.sort is not None and self.sort not in (*self.groups, *self.figures):
            raise ValueError("solo se puede ordenar por una columna del informe")
        if self.direction not in (None, "asc", "desc"):
            raise ValueError("el orden es ascendente o descendente")
        if self.rows is not None and not 1 <= self.rows <= MAX_ROWS:
            raise ValueError(f"las filas van de 1 a {MAX_ROWS}")


@dataclass(frozen=True, slots=True)
class Cell:
    key: str | None
    label: str
    code: str | None = None     # El código del producto.


@dataclass(frozen=True, slots=True)
class Row:
    groups: list[Cell]
    values: dict[str, object]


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


@dataclass(frozen=True, slots=True)
class Report:
    timezone: str
    date_from: date
    date_to: date
    definition: Definition
    by_currency: list[CurrencyReport]


def has_costs(session: Session, access: CompanyAccess) -> bool:
    return margins.has_costs(session, access)


def run(session: Session, *, access: CompanyAccess, definition: Definition, date_from: date,
        date_to: date, place: Place = EVERYWHERE, offset: int = 0,
        page_size: int | None = PAGE_SIZE) -> Report:
    """El informe. Con `page_size`, solo una página de filas; sin él, todas (para el archivo)."""
    access.require(Permission.VIEW)
    if (any(FIGURES[f].needs_costs for f in definition.figures)
            and not margins.has_costs(session, access)):
        raise ValueError("tus ventas no traen el coste: no se puede ver el margen ni el coste")
    try:
        session.execute(select(func.set_config("statement_timeout", str(TIMEOUT_MS), True)))
        more_work_memory(session)
        _more_processes(session)
        report = _run(session, access, definition, date_from, date_to, place, offset, page_size)
        session.execute(select(func.set_config("statement_timeout", "0", True)))
    except OperationalError as exc:
        if not isinstance(exc.orig, QueryCanceled):
            raise
        session.rollback()
        raise ValueError(TOO_SLOW) from None
    return report


def _more_processes(session: Session) -> None:
    """Que PostgreSQL reparta la lectura entre varios procesos también cuando cree que no
    compensa: con estas sumas tarda la mitad o menos. Solo hasta el final de la transacción."""
    for name, value in (("parallel_setup_cost", "0"), ("parallel_tuple_cost", "0.001"),
                        ("min_parallel_table_scan_size", "0"), ("max_parallel_workers_per_gather", "4")):
        session.execute(select(func.set_config(name, value, True)))


def _run(session, access, definition, date_from, date_to, place, offset, page_size) -> Report:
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
        raise ValueError(TOO_MANY)
    # Con decenas de miles de filas, leerlas por posición ahorra medio segundo.
    width = 1 + len(keys)       # La moneda y las claves; después, las sumas.
    columns = [column.name for column in sums]
    found = {tuple(row[:width]): (tuple(row[:width]), dict(zip(columns, row[width:])))
             for row in grouped}
    # Lo que se suma, en el total es la suma de las filas: no hace falta leer otra vez.
    totals: dict[str, dict] = {}
    for (currency, *_), data in found.values():
        total = totals.setdefault(currency, {})
        for name in columns:
            _add(total, name, data[name])
    for name in needed & set(_DISTINCT):
        for key, count in _distinct(session, lines, keys, _DISTINCT[name]).items():
            found[key][1][name] = count
        for (currency,), count in _distinct(session, lines, [], _DISTINCT[name]).items():
            totals[currency][name] = count

    names = _names(session, lines, definition.groups)
    by_currency: dict[str, list[Row]] = {}
    for row, data in found.values():
        by_currency.setdefault(row[0], []).append(
            Row(_cells(definition.groups, row, names), _values(definition.figures, data)))
    charts = _charts(definition, found.values(), week_start, date_from, date_to)

    result = []
    for currency in sorted(by_currency):
        rows = _sorted(by_currency[currency], definition)
        kept = rows[:definition.rows or MAX_ROWS]
        page = kept if page_size is None else kept[offset:offset + page_size]
        result.append(CurrencyReport(
            currency, page, _values(definition.figures, totals[currency]), len(rows), len(kept),
            charts.get(currency)))
    return Report(tz.key, date_from, date_to, definition, result)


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
        missing = GROUPS[group][1]
        if group in _TIME:
            start = row[i]
            found.append(Cell(start.isoformat(), time_label(group, start)))
            i += 1
        elif group in ("country", "region"):
            code, label = row[i], row[i + 1]
            key = country_key(code, label)
            country = country_name(code) if code else label or "Sin país"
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
                found.append(Cell("discounts", "Descuentos"))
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


_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
           "septiembre", "octubre", "noviembre", "diciembre")


def time_label(group: str, start: date) -> str:
    if group == "day":
        return f"{start:%d/%m/%Y}"
    if group == "week":
        return f"Semana del {start:%d/%m/%Y}"
    if group == "month":
        return f"{_MONTHS[start.month - 1]} de {start.year}"
    if group == "quarter":
        return f"T{(start.month + 2) // 3} {start.year}"
    return str(start.year)


def _sorted(rows: list[Row], definition: Definition) -> list[Row]:
    """Por la columna pedida; sin ella, el tiempo en orden o la primera cifra de más a menos.
    Lo que no tiene dato va al final y los empates, por los nombres."""
    by = definition.sort or (definition.groups[0] if definition.groups[0] in _TIME
                             else definition.figures[0])
    direction = definition.direction or ("asc" if by in definition.groups else "desc")

    def cell_order(cell: Cell, group: str):
        if group in _TIME:
            return (False, cell.key)
        return (cell.key is None, cell.label.casefold(), cell.key or "")

    rows = sorted(rows, key=lambda r: [cell_order(c, g) for c, g in zip(r.groups, definition.groups)])
    reverse = direction == "desc"
    if by in definition.groups:
        position = definition.groups.index(by)
        return sorted(rows, key=lambda r: cell_order(r.groups[position], by), reverse=reverse)
    with_value = sorted((r for r in rows if r.values[by] is not None),
                        key=lambda r: r.values[by], reverse=reverse)
    return with_value + [r for r in rows if r.values[by] is None]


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
