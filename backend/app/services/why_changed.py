"""Por qué han cambiado las ventas (IMPROVEMENTS.md, mejora 44; D108).

- Los periodos y sus motivos de no comparar son los del panel (D24, D74 y D86).
- Ventas netas = pedidos × importe medio. El cambio se reparte entre los dos de forma simétrica,
  Δpedidos × media de los importes medios + Δimporte medio × media de pedidos, que suma justo la
  diferencia. Las ventas netas que no están en ningún pedido (devoluciones o descuentos sueltos)
  son un tercer motivo, a la vista.
- Al céntimo: el último sumando se calcula restando, para que la suma cuadre.
- Después, qué productos, categorías, tiendas y países suman y restan más, y «el resto».
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, func, or_, select, tuple_
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import more_work_memory, most_frequent_forms
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, Comparison
from app.services.places import (EVERYWHERE, Place, country_key, group_key, text_key)
from app.services.products import PRODUCT_TYPES, ranked_names
from app.services.sales import counted_sales_lines

TOP = 5
_ZERO = Decimal("0")

DEFINITIONS = texts({
    "split": "Ventas netas = pedidos × importe medio. El cambio se reparte entre los dos: la "
             "diferencia de pedidos por la media de los dos importes medios, y la diferencia de "
             "importe medio por la media de los dos números de pedidos. Juntas suman exactamente "
             "la diferencia; el redondeo se ajusta al céntimo.",
    "orders": "Los pedidos son los mismos que en «Hoy». El importe medio antes de devoluciones "
              "solo cuenta lo que está en un pedido; el importe medio por pedido de las cifras, "
              "también las devoluciones y los descuentos sueltos.",
    "other": "Devoluciones, anulaciones y descuentos que no están en ningún pedido (un documento "
             "sin ventas, o sin número): van aparte, para que no parezca que cada pedido fue más "
             "pequeño.",
    "lists": "Cuánto han cambiado las ventas netas de cada uno. Los productos y las categorías "
             "no incluyen los descuentos. «El resto» es lo que falta para llegar al total.",
})


@dataclass(frozen=True, slots=True)
class Figures:
    net_sales: Decimal
    orders: int | None                  # None: alguna venta no tiene número de documento.
    average_order: Decimal | None       # De lo que está en pedidos.
    outside_orders: Decimal | None


@dataclass(frozen=True, slots=True)
class Split:
    orders: Decimal
    average_order: Decimal
    outside_orders: Decimal


@dataclass(frozen=True, slots=True)
class Item:
    key: str
    name: str | None                    # None: sin ese dato (o un país con código ISO).
    country_code: str | None
    change: Decimal


@dataclass(frozen=True, slots=True)
class Breakdown:
    up: list[Item]
    down: list[Item]
    rest: Decimal


@dataclass(frozen=True, slots=True)
class CurrencyWhy:
    currency: str
    current: Figures
    previous: Figures
    change: Decimal
    split: Split | None
    split_reason: str | None
    products: Breakdown
    categories: Breakdown | None        # None: ninguna venta tiene ese dato.
    stores: Breakdown | None
    countries: Breakdown | None


@dataclass(frozen=True, slots=True)
class WhyChanged:
    date_from: date
    date_to: date
    previous_from: date | None
    previous_to: date | None
    reason: str | None                  # Por qué no hay comparación.
    length_warning: str | None
    by_currency: list[CurrencyWhy]


def _cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), ROUND_HALF_UP)


def why_changed(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
                place: Place = EVERYWHERE, compare: Comparison = Comparison.PREVIOUS,
                compare_from: date | None = None,
                compare_to: date | None = None) -> WhyChanged:
    result = indicators.summary(session, access=access, date_from=date_from, date_to=date_to,
                                place=place, compare=compare, compare_from=compare_from,
                                compare_to=compare_to)
    other = result.previous
    if other is None:
        return WhyChanged(date_from, date_to, None, None,
                          result.comparison_unavailable_reason, None, [])
    tz = ZoneInfo(result.timezone)
    more_work_memory(session)
    lines = place.limit(counted_sales_lines(access)).where(
        SalesLine.line_type.in_(NET_SALES_TYPES))
    now = _between(date_from, date_to, tz)
    before = _between(other.date_from, other.date_to, tz)

    figures_now = _figures(session, lines.where(now))
    figures_before = _figures(session, lines.where(before))
    both = lines.where(or_(now, before))
    changes, names = _changes(session, both, now, before)
    names = names | {"product": _product_names(session, both, changes), "country": {}}

    blocks = []
    for currency in sorted(set(figures_now) | set(figures_before)):
        nothing = Figures(_ZERO, 0, None, _ZERO)
        current = figures_now.get(currency, nothing)
        previous = figures_before.get(currency, nothing)
        change = _cents(current.net_sales) - _cents(previous.net_sales)
        split, reason = _split(current, previous, change)
        found = changes.get(currency, {})
        blocks.append(CurrencyWhy(
            currency, _rounded(current), _rounded(previous), change, split, reason,
            _breakdown(_known(found.get("product", {})), change, names["product"]),
            *[_breakdown(found[kind], change, names[kind])
              if any(key is not None for key in found.get(kind, {})) else None
              for kind in ("category", "store", "country")]))
    return WhyChanged(date_from, date_to, other.date_from, other.date_to, None,
                      result.length_warning, blocks)


def _between(date_from: date, date_to: date, tz: ZoneInfo):
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    return and_(SalesLine.transaction_date >= start, SalesLine.transaction_date < end)


def _figures(session: Session, lines) -> dict[str, Figures]:
    """Por moneda: ventas netas, pedidos y lo que queda fuera de ellos, documento a documento."""
    is_sale = SalesLine.line_type == LineType.SALE
    documents = (lines.with_only_columns(
        SalesLine.currency.label("currency"), SalesLine.document_id.label("document"),
        func.sum(SalesLine.amount).label("net"),
        func.count().filter(is_sale).label("sales"))
        .group_by(SalesLine.currency, SalesLine.document_id).subquery("documents"))
    order = and_(documents.c.document.is_not(None), documents.c.sales > 0)
    rows = session.execute(select(
        documents.c.currency, func.sum(documents.c.net),
        func.coalesce(func.sum(documents.c.net).filter(order), 0),
        func.count().filter(order),
        func.coalesce(func.sum(documents.c.sales).filter(documents.c.document.is_(None)), 0))
        .group_by(documents.c.currency)).all()
    result = {}
    for currency, net, in_orders, orders, without_document in rows:
        if without_document:
            result[currency] = Figures(net, None, None, None)
        else:
            result[currency] = Figures(net, orders, in_orders / orders if orders else None,
                                       net - in_orders)
    return result


def _rounded(figures: Figures) -> Figures:
    return Figures(_cents(figures.net_sales), figures.orders,
                   None if figures.average_order is None else _cents(figures.average_order),
                   None if figures.outside_orders is None else _cents(figures.outside_orders))


def _split(current: Figures, previous: Figures, change: Decimal) -> tuple[Split | None, str | None]:
    if current.orders is None or previous.orders is None:
        return None, (_("Alguna venta no tiene número de documento: no se pueden contar los "
                      "pedidos, así que no se puede repartir el cambio."))
    if not current.orders and not previous.orders:
        return None, _("No hay pedidos en ninguno de los dos periodos: no se puede repartir el cambio.")
    if not current.orders:
        return None, _("No hay pedidos en el periodo elegido: no se puede repartir el cambio.")
    if not previous.orders:
        return None, (_("No hay pedidos en el periodo con el que se compara: no se puede repartir "
                      "el cambio."))
    orders = _cents((current.orders - previous.orders)
                    * (current.average_order + previous.average_order) / 2)
    outside = _cents(current.outside_orders - previous.outside_orders)
    return Split(orders, change - orders - outside, outside), None


def _changes(session: Session, lines, now, before) -> tuple[dict, dict]:
    """{moneda: {tipo: {grupo: diferencia}}} y los nombres de categorías y tiendas, en una sola
    pasada por las líneas de los dos periodos. El grupo None es «sin ese dato».

    Se agrupa primero por el texto tal como viene, y la clave (D55) se calcula sobre esos pocos
    grupos: hacerlo línea a línea tarda el doble."""
    of_product = SalesLine.line_type.in_(PRODUCT_TYPES)
    rows = (lines.with_only_columns(
        SalesLine.currency.label("currency"),
        case((of_product, SalesLine.product_ref.collate("C"))).label("product"),
        SalesLine.product_category.label("category"),
        SalesLine.store.label("store"),
        SalesLine.country_code.label("code"),
        case((SalesLine.country_code.is_(None), SalesLine.country_label)).label("label"),
        of_product.label("of_product"),
        SalesLine.transaction_date.label("moment"),
        (func.coalesce(case((now, SalesLine.amount)), 0)
         - func.coalesce(case((before, SalesLine.amount)), 0)).label("change"))
        .subquery("changed"))
    kinds = [[rows.c.product], [rows.c.category], [rows.c.store], [rows.c.code, rows.c.label]]
    grouped = select(
        rows.c.currency, rows.c.product, rows.c.category, rows.c.store, rows.c.code, rows.c.label,
        func.grouping(rows.c.product).label("no_product"),
        func.grouping(rows.c.category).label("no_category"),
        func.grouping(rows.c.store).label("no_store"),
        func.sum(rows.c.change).label("change"),
        func.sum(rows.c.change).filter(rows.c.of_product).label("product_change"),
        func.count().label("times"), func.max(rows.c.moment).label("last")
    ).group_by(func.grouping_sets(*[tuple_(rows.c.currency, *columns)
                                    for columns in kinds])).subquery("grouped")
    query = select(grouped, text_key(grouped.c.category).label("category_key"),
                   text_key(grouped.c.store).label("store_key"))

    changes: dict = {}
    forms: dict = {"category": {}, "store": {}}
    for row in session.execute(query):
        if not row.no_product:
            kind, key, value = "product", row.product, row.change
        elif not row.no_category:
            kind, key, value = "category", row.category_key, row.product_change
        elif not row.no_store:
            kind, key, value = "store", row.store_key, row.change
        else:
            kind, key = "country", (row.code, row.label) if row.code or row.label else None
            value = row.change
        if kind in forms and key is not None:
            form = getattr(row, kind)
            times, last = forms[kind].get((key, form), (0, row.last))
            forms[kind][key, form] = (times + row.times, max(last, row.last))
        if value is not None:
            found = changes.setdefault(row.currency, {}).setdefault(kind, {})
            found[key] = found.get(key, _ZERO) + value
    names = {kind: most_frequent_forms((key, form, times, last)
                                       for (key, form), (times, last) in seen.items())
             for kind, seen in forms.items()}
    return changes, names


def _product_names(session: Session, lines, changes: dict) -> dict:
    """El nombre (D35) de los productos que salen en las listas."""
    refs = set()
    for found in changes.values():
        listed = _breakdown(_known(found.get("product", {})), _ZERO, {})
        refs |= {item.key for item in listed.up + listed.down}
    if not refs:
        return {}
    ranked = ranked_names(lines.where(SalesLine.line_type.in_(PRODUCT_TYPES),
                                      SalesLine.product_ref.in_(sorted(refs))))
    names = dict(session.execute(
        select(ranked.c.ref, ranked.c.name).where(ranked.c.position == 1)).all())
    return {ref: names.get(ref) or ref for ref in refs}


def _known(found: dict) -> dict:
    return {key: value for key, value in found.items() if key is not None}


def _item(key, change: Decimal, names: dict) -> Item:
    if isinstance(key, tuple):          # Un país: (código ISO, texto sin código).
        code, label = key
        return Item(country_key(code, label), label, code, change)
    if key is None:
        return Item(group_key(None), None, None, change)
    return Item(key, names.get(key, key), None, change)


def _breakdown(found: dict, total: Decimal, names: dict) -> Breakdown:
    """Los que más suman y los que más restan. En los productos, lo que no es de ninguno (sin
    código o descuentos) va en «el resto»; en lo demás, «sin ese dato» es un grupo más."""
    changes = [(_cents(value), key) for key, value in found.items()]

    def biggest(pairs) -> list:
        return sorted(pairs, key=lambda pair: (-abs(pair[0]), str(pair[1])))[:TOP]

    up = biggest(p for p in changes if p[0] > 0)
    down = biggest(p for p in changes if p[0] < 0)
    return Breakdown([_item(key, value, names) for value, key in up],
                     [_item(key, value, names) for value, key in down],
                     total - sum((value for value, _ in up + down), _ZERO))
