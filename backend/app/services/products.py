"""Análisis de productos (InsightFlow.md §7.2, D34, D35 y D54).

- Ventas netas de un producto: ventas + anulaciones + devoluciones de su código.
  Los descuentos no son de ningún producto: se dan aparte, como lo que falta para
  llegar a las ventas netas del panel (D1).
- Unidades: las de D24; sin dato si alguna de esas líneas no tiene cantidad.
- Nombre: la descripción más frecuente en lo consultado; si empatan, la más
  reciente y después la primera por orden alfabético (D35).
- Siempre por moneda (D24), con las cargas confirmadas del periodo en la zona de
  la empresa, y, si se pide, solo de un país (su clave de geography).

Como el RFM, recorre las líneas del periodo; no hay totales precalculados por
producto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Select, case, func, literal, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import CodeKind, SalesLine
from app.services import margins, merges, product_abc
from app.services.access import CompanyAccess
from app.services.analysis import (filled_series, lines_in_period, local_period_start,
                                   most_frequent_forms, share)
from app.services.compare import Compare, Compared, compared, with_other_period
from app.services.imports.canonical import LineType
from app.services.indicators import UNIT_TYPES, Granularity, OtherPeriod, week_start_of
from app.services.pagination import Direction, Page, sorted_page
from app.services.places import EVERYWHERE, Place, group_key, text_key
from app.services.sales import counted_sales_lines

# D34: lo que cuenta en las ventas netas de un producto. Son los tipos de las unidades.
PRODUCT_TYPES = UNIT_TYPES

# D54: con más líneas, el gráfico no se lee.
MAX_COMPARED = 5


DEFINITIONS = texts({
    "net_sales": "Ventas + anulaciones + devoluciones del producto. Sin descuentos, que no son "
                 "de ningún producto: por eso la suma de los productos no es la del panel.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
             "líneas no tiene cantidad.",
    "name": "La descripción más frecuente del producto en lo consultado; si empatan, la más "
            "reciente.",
    "discounts": "Descuentos del periodo: cuentan en las ventas netas del panel, pero no en las "
                 "de ningún producto.",
    "without_product": "Ventas, anulaciones o devoluciones sin código de producto: tampoco "
                       "están en la lista.",
})

COMPARISON_DEFINITIONS = texts({
    "net_sales": DEFINITIONS["net_sales"],
    "units": DEFINITIONS["units"],
    "share": "Ventas netas del producto / ventas netas de todos los productos de la moneda × 100. "
             "Sin porcentaje si el total es 0 o negativo.",
})


class ProductOrder(StrEnum):
    NET_SALES = "net_sales"
    UNITS = "units"
    NAME = "name"
    MARGIN = "margin"
    CHANGE = "change"               # La diferencia con el otro periodo (D120).


@dataclass(frozen=True, slots=True)
class ProductSales:
    product_ref: str
    product_name: str | None
    names: int                      # Descripciones distintas en lo consultado.
    net_sales: Decimal
    units: Decimal | None
    abc_group: str | None = None    # D82; en la ficha de un cliente, nunca.
    margin: margins.Margin | None = None
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class CurrencyProducts:
    currency: str
    products: int
    net_sales: Decimal              # Suma de los productos.
    discounts: Decimal
    lines_without_product: int
    net_sales_without_product: Decimal
    margin: margins.Margin | None = None        # La de todos los productos (D79).
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class ProductSummary:
    timezone: str
    date_from: date
    date_to: date
    country: str | None
    region: str | None
    by_currency: list[CurrencyProducts]
    comparison: OtherPeriod | None = None


@dataclass(frozen=True, slots=True)
class ComparedProduct:
    product_ref: str
    product_name: str | None
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    points: list[tuple[date, Decimal]]


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE, compare: Compare | None = None) -> ProductSummary:
    """Por moneda: cuántos productos hay, cuánto suman y lo que queda fuera de la lista."""
    zero = Decimal("0")
    return with_other_period(
        session, access, compare, date_from, date_to,
        lambda start, end: _summary(session, access, start, end, place),
        empty_block={"products": 0, "discounts": zero, "lines_without_product": 0,
                     "net_sales_without_product": zero})


def _summary(session: Session, access: CompanyAccess, date_from: date, date_to: date,
             place: Place) -> ProductSummary:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    is_product_line = SalesLine.line_type.in_(PRODUCT_TYPES)
    has_ref = SalesLine.product_ref.is_not(None)
    zero = literal(Decimal("0"))
    rows = session.execute(
        lines.where(SalesLine.line_type.in_((*PRODUCT_TYPES, LineType.DISCOUNT)))
        .with_only_columns(
            SalesLine.currency,
            func.count(SalesLine.product_ref.distinct()).filter(is_product_line),
            func.coalesce(func.sum(SalesLine.amount).filter(is_product_line, has_ref), zero),
            func.coalesce(func.sum(SalesLine.amount)
                          .filter(SalesLine.line_type == LineType.DISCOUNT), zero),
            func.count().filter(is_product_line, ~has_ref),
            func.coalesce(func.sum(SalesLine.amount).filter(is_product_line, ~has_ref), zero))
        .group_by(SalesLine.currency).order_by(SalesLine.currency)).all()
    costs = {}
    if margins.has_costs(session, access):
        for currency, net, *figures in session.execute(
                lines.where(is_product_line, has_ref)
                .with_only_columns(SalesLine.currency, func.sum(SalesLine.amount),
                                   *margins.line_columns())
                .group_by(SalesLine.currency)):
            costs[currency] = margins.margin_of(net, *figures)
        for row in rows:
            costs.setdefault(row[0], margins.margin_of(zero.value, zero.value, zero.value, 0))
    return ProductSummary(tz.key, date_from, date_to, place.country, place.region,
                          [CurrencyProducts(*row, costs.get(row[0])) for row in rows])


def ranking(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
            date_to: date, order: ProductOrder = ProductOrder.NET_SALES,
            place: Place = EVERYWHERE, limit: int = 50, after: str | None = None,
            customer: str | None = None,
            direction: Direction | None = None,
            group: product_abc.AbcGroup | None = None,
            compare: Compare | None = None) -> Page[ProductSales]:
    """Los productos de una moneda, ordenados por ventas netas, unidades o nombre, por páginas.

    Sin `direction`, las cifras van de más a menos y el nombre, de la A a la Z. Los empates se
    ordenan por código, y lo que no tiene dato va al final (T55). `after` es el `next_cursor`
    de la página anterior.
    Con `customer`, solo lo que ha comprado ese cliente (D73). Sin él, cada producto lleva su
    grupo A, B o C (D82) y `group` deja solo los de uno.
    Con `compare`, cada uno lleva sus ventas netas del otro periodo, y también salen los que
    solo se vendieron en él (D120). Sin poder comparar, el orden por la diferencia es el de las
    ventas netas.
    """
    def lines_of(start: date, end: date) -> Select:
        _, lines = lines_in_period(session, access, start, end, place)
        lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
                            SalesLine.product_ref.is_not(None))
        if customer is not None:
            lines = lines.where(merges.is_one_of(session, access, CodeKind.CUSTOMER, [customer]))
        return lines

    lines = lines_of(date_from, date_to)
    other = compare.period(session, access, date_from, date_to) if compare else None
    comparing = other is not None and other.date_from is not None
    if order is ProductOrder.CHANGE and not comparing:
        order = ProductOrder.NET_SALES
    without_quantity = func.count().filter(SalesLine.quantity.is_(None))
    totals = (lines.with_only_columns(
        SalesLine.product_ref.label("ref"),
        func.sum(SalesLine.amount).label("net"),
        case((without_quantity > 0, None), else_=func.sum(SalesLine.quantity)).label("units"),
        *margins.line_columns())
        .group_by(SalesLine.product_ref).subquery("totals"))
    ranked = ranked_names(lines)
    if comparing:
        old_lines = lines_of(other.date_from, other.date_to)
        old = (old_lines.with_only_columns(SalesLine.product_ref.label("ref"),
                                           func.sum(SalesLine.amount).label("net"))
               .group_by(SalesLine.product_ref).subquery("old"))
        # Los que solo están en el otro periodo, con 0 en este.
        none = literal(Decimal("0"))
        both = totals.join(old, old.c.ref == totals.c.ref, full=True)
        totals = (select(func.coalesce(totals.c.ref, old.c.ref).label("ref"),
                         func.coalesce(totals.c.net, none).label("net"),
                         case((totals.c.ref.is_(None), none), else_=totals.c.units).label("units"),
                         *(func.coalesce(totals.c[name], 0).label(name)
                           for name in ("costed_net", "cost", "costed_lines")),
                         func.coalesce(old.c.net, none).label("previous"))
                  .select_from(both).subquery("both"))
        # El nombre de este periodo y, si no se vendió, el del otro.
        old_names = ranked_names(old_lines, "old_ranked")
        first, second = (select(names).where(names.c.position == 1).subquery()
                         for names in (ranked, old_names))
        ranked = (select(func.coalesce(first.c.ref, second.c.ref).label("ref"),
                         func.coalesce(first.c.name, second.c.name).label("name"),
                         literal(1).label("position"),
                         func.coalesce(first.c.names, second.c.names).label("names"))
                  .select_from(first.join(second, first.c.ref == second.c.ref, full=True))
                  .subquery("names_of_both"))

    value, type_ = {ProductOrder.NET_SALES: (totals.c.net, "number"),
                    ProductOrder.UNITS: (totals.c.units, "number"),
                    ProductOrder.NAME: (func.lower(ranked.c.name), "text"),
                    ProductOrder.MARGIN: (margins.sortable(
                        totals.c.net, totals.c.costed_net, totals.c.cost,
                        totals.c.costed_lines), "number"),
                    ProductOrder.CHANGE: ((totals.c.net - totals.c.previous) if comparing
                                          else totals.c.net, "number")}[order]
    if direction is None:
        direction = Direction.ASC if order is ProductOrder.NAME else Direction.DESC
    query = (select(totals.c.ref, totals.c.net, totals.c.units, ranked.c.name,
                    totals.c.costed_net, totals.c.cost, totals.c.costed_lines,
                    func.coalesce(ranked.c.names, 0).label("names"))
             .outerjoin(ranked, (ranked.c.ref == totals.c.ref) & (ranked.c.position == 1)))
    if comparing:
        query = query.add_columns(totals.c.previous)
    if customer is None:
        groups = product_abc.grouped(lines)
        query = (query.add_columns(groups.c.abc)
                 .outerjoin(groups, groups.c.ref == totals.c.ref))
        if group is not None:
            query = query.where(groups.c.abc == group.value)
    kind = repr(("products", currency, order.value, group and group.value, place, customer, compare))
    rows, next_cursor = sorted_page(session, query, value=value, key=totals.c.ref, type_=type_,
                                    direction=direction, limit=limit, after=after, kind=kind)
    # En la ficha de un cliente no se habla de márgenes.
    with_margin = customer is None and margins.has_costs(session, access)
    items = [ProductSales(row.ref, row.name, row.names, row.net, row.units,
                          row._mapping.get("abc"),
                          margins.margin_of(row.net, row.costed_net, row.cost, row.costed_lines)
                          if with_margin else None,
                          compared(row.net, row.previous) if comparing else None) for row in rows]
    return Page(items=items, next_cursor=next_cursor)


def ranked_names(lines: Select, name: str = "ranked"):
    """Las descripciones de cada producto en esas líneas, por orden de preferencia (D35): la de
    `position` 1 es su nombre. `names` es cuántas distintas tiene."""
    names = (lines.where(SalesLine.product_name.is_not(None)).with_only_columns(
        SalesLine.product_ref.label("ref"), SalesLine.product_name.label("name"),
        func.count().label("n"), func.max(SalesLine.transaction_date).label("last"))
        .group_by(SalesLine.product_ref, SalesLine.product_name).subquery("names"))
    return select(
        names.c.ref, names.c.name,
        func.row_number().over(partition_by=names.c.ref,
                               order_by=(names.c.n.desc(), names.c.last.desc(),
                                         names.c.name.asc())).label("position"),
        func.count().over(partition_by=names.c.ref).label("names")).subquery(name)


def product_evolution(session: Session, *, access: CompanyAccess, currency: str,
                      product_ref: str, date_from: date, date_to: date,
                      granularity: Granularity,
                      place: Place = EVERYWHERE) -> list[tuple[date, Decimal]]:
    """Ventas netas de un producto por día, semana o mes; los periodos sin ventas, con 0."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    start = local_period_start(granularity, tz, week_start_of(session, access))
    rows = session.execute(
        lines.where(SalesLine.currency == currency,
                    merges.is_one_of(session, access, CodeKind.PRODUCT, [product_ref]),
                    SalesLine.line_type.in_(PRODUCT_TYPES))
        .with_only_columns(start, func.sum(SalesLine.amount))
        .group_by(start)).all()
    return filled_series(rows, date_from, date_to, granularity,
                         week_start_of(session, access))


def comparison(session: Session, *, access: CompanyAccess, currency: str,
               product_refs: list[str], date_from: date, date_to: date,
               granularity: Granularity, place: Place = EVERYWHERE) -> list[ComparedProduct]:
    """Varios productos en los mismos periodos, en el orden pedido (D54).

    Uno sin ventas en el periodo sale con 0: sigue siendo parte de la comparación.
    """
    refs = list(dict.fromkeys(product_refs))
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
                        SalesLine.product_ref.is_not(None))
    total = session.scalar(lines.with_only_columns(func.sum(SalesLine.amount))) or Decimal("0")
    chosen = lines.where(merges.is_one_of(session, access, CodeKind.PRODUCT, refs))
    names = most_frequent_forms(session.execute(
        chosen.where(SalesLine.product_name.is_not(None))
        .with_only_columns(SalesLine.product_ref, SalesLine.product_name, func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(SalesLine.product_ref, SalesLine.product_name)).all())
    series = compared_series(session, chosen, SalesLine.product_ref, refs, tz, date_from, date_to,
                             granularity, week_start_of(session, access))
    return [ComparedProduct(ref, names.get(ref), net, units, share(net, total), points)
            for ref, (net, units, points) in series.items()]


def net_sales_of(session: Session, *, access: CompanyAccess, currency: str, product_ref: str,
                 date_from: date, date_to: date, place: Place = EVERYWHERE) -> Decimal:
    """Las ventas netas de un producto en un periodo."""
    _, lines = lines_in_period(session, access, date_from, date_to, place)
    return session.scalar(
        lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
                    merges.is_one_of(session, access, CodeKind.PRODUCT, [product_ref]))
        .with_only_columns(func.sum(SalesLine.amount))) or Decimal("0")


def model_of(session: Session, *, access: CompanyAccess,
             product_ref: str) -> tuple[str, str] | None:
    """El modelo (D124) con el que más líneas tiene un producto, en toda la historia: su clave y
    su nombre. None si ninguna lo trae."""
    text = text_key(SalesLine.product_model)
    rows = session.execute(
        counted_sales_lines(access)
        .where(merges.is_one_of(session, access, CodeKind.PRODUCT, [product_ref]),
               SalesLine.line_type.in_(PRODUCT_TYPES), SalesLine.product_model.is_not(None))
        .with_only_columns(text, SalesLine.product_model, func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(text, SalesLine.product_model)).all()
    if not rows:
        return None
    lines: dict[str, int] = {}
    for found, _form, count, _last in rows:
        lines[found] = lines.get(found, 0) + count
    most = min(lines, key=lambda found: (-lines[found], found))
    return group_key(most), most_frequent_forms(rows)[most]


def compared_series(session: Session, lines, group, keys: list, tz, date_from: date,
                    date_to: date, granularity: Granularity, week_start: int) -> dict:
    """De cada grupo de `keys`: ventas netas, unidades (D24) y ventas netas por periodo."""
    start = local_period_start(granularity, tz, week_start)
    amounts: dict = {key: {} for key in keys}
    units: dict = {key: Decimal("0") for key in keys}
    for key, day, net, quantity, without_quantity in session.execute(
            lines.with_only_columns(group, start, func.sum(SalesLine.amount),
                                    func.sum(SalesLine.quantity),
                                    func.count().filter(SalesLine.quantity.is_(None)))
            .group_by(group, start)):
        amounts[key][day] = net
        if without_quantity or units[key] is None:
            units[key] = None
        else:
            units[key] += quantity
    return {key: (sum(amounts[key].values(), Decimal("0")), units[key],
                  filled_series(amounts[key].items(), date_from, date_to, granularity,
                                week_start))
            for key in keys}
