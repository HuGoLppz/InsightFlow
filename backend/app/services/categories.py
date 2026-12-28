"""Ventas por categoría de producto (InsightFlow.md §7.2, D55).

- Cada línea cuenta en la categoría con la que vino: si un producto cambia de
  categoría, sus ventas anteriores se quedan donde estaban.
- Los textos que solo cambian en mayúsculas o espacios van juntos; se muestra la
  forma más frecuente. Las líneas sin categoría van en la suya, «none».
- Las cifras son las de los productos (D34): sin descuentos, que no son de ninguno.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import SalesLine
from app.services import margins
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, most_frequent_forms, share
from app.services.compare import Compare, Compared, with_other_period
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity, OtherPeriod, week_start_of
from app.services.places import EVERYWHERE, Place, group_key, group_text, text_key
from app.services.products import PRODUCT_TYPES, compared_series

DEFINITIONS = texts({
    "category": "La categoría que trae cada línea del archivo: si un producto cambia de "
                "categoría, sus ventas anteriores se quedan en la antigua. No se distinguen "
                "mayúsculas ni espacios sobrantes; se muestra la forma más frecuente.",
    "net_sales": "Ventas + anulaciones + devoluciones de la categoría. Sin descuentos, que no son "
                 "de ningún producto: por eso la suma de las categorías no es la del panel.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
             "líneas no tiene cantidad.",
    "products": "Códigos de producto distintos con alguna línea en la categoría.",
    "share": "Ventas netas de la categoría / suma de las categorías de la moneda × 100. Sin "
             "porcentaje si el total es 0 o negativo.",
})


@dataclass(frozen=True, slots=True)
class CategorySales:
    key: str
    category: str | None            # La forma más frecuente del texto.
    products: int
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    margin: margins.Margin | None = None
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class CurrencyCategories:
    currency: str
    net_sales: Decimal              # Suma de las categorías.
    discounts: Decimal
    categories: list[CategorySales]
    margin: margins.Margin | None = None
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class CategorySummary:
    timezone: str
    date_from: date
    date_to: date
    country: str | None
    region: str | None
    by_currency: list[CurrencyCategories]
    comparison: OtherPeriod | None = None


def categories(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
               place: Place = EVERYWHERE, compare: Compare | None = None) -> CategorySummary:
    """Ventas netas, unidades y productos de cada categoría del periodo, por moneda."""
    return by_text(session, SalesLine.product_category, access=access, date_from=date_from,
                   date_to=date_to, place=place, compare=compare)


def by_text(session: Session, column, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE, compare: Compare | None = None) -> CategorySummary:
    """Lo mismo por cualquier texto del producto: su categoría o su modelo (D124)."""
    return with_other_period(
        session, access, compare, date_from, date_to,
        lambda start, end: _categories(session, access, start, end, place, column),
        rows="categories", key=lambda c: c.key,
        empty_row={"products": 0, "units": Decimal("0"), "share_pct": None},
        empty_block={"discounts": Decimal("0")})


def _categories(session: Session, access: CompanyAccess, date_from: date, date_to: date,
                place: Place, column) -> CategorySummary:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    category = text_key(column)
    product_lines = lines.where(SalesLine.line_type.in_(PRODUCT_TYPES))
    without_quantity = func.count().filter(SalesLine.quantity.is_(None))
    rows = session.execute(product_lines.with_only_columns(
        SalesLine.currency, category.label("category"),
        func.count(SalesLine.product_ref.distinct()).label("products"),
        func.sum(SalesLine.amount).label("net"),
        case((without_quantity > 0, None), else_=func.sum(SalesLine.quantity)).label("units"),
        *margins.line_columns())
        .group_by(SalesLine.currency, category)).all()
    with_margin = margins.has_costs(session, access)
    forms = most_frequent_forms(session.execute(
        product_lines.where(column.is_not(None))
        .with_only_columns(category, column, func.count(), func.max(SalesLine.transaction_date))
        .group_by(category, column)).all())
    discounts = dict(session.execute(
        lines.where(SalesLine.line_type == LineType.DISCOUNT)
        .with_only_columns(SalesLine.currency, func.sum(SalesLine.amount))
        .group_by(SalesLine.currency)).all())

    by_currency: dict[str, list] = {currency: [] for currency in discounts}
    for row in rows:
        by_currency.setdefault(row.currency, []).append(row)
    result = []
    for currency in sorted(by_currency):
        group = by_currency[currency]
        total = sum((r.net for r in group), Decimal("0"))
        items = [CategorySales(group_key(r.category), forms.get(r.category), r.products, r.net,
                               r.units, share(r.net, total),
                               margins.margin_of(r.net, r.costed_net, r.cost, r.costed_lines)
                               if with_margin else None) for r in group]
        items.sort(key=lambda c: (-c.net_sales, c.category is None, c.key))
        result.append(CurrencyCategories(currency, total, discounts.get(currency, Decimal("0")),
                                         items, margins.total(total, group) if with_margin
                                         else None))
    return CategorySummary(tz.key, date_from, date_to, place.country, place.region, result)


def comparison(session: Session, *, access: CompanyAccess, currency: str, keys: list[str],
               date_from: date, date_to: date, granularity: Granularity,
               place: Place = EVERYWHERE) -> dict[str, list[tuple[date, Decimal]]]:
    """Ventas netas por periodo de varias categorías (por su clave), en el orden pedido (D54)."""
    texts = {key: group_text(key, _("la categoría no es válida: usa una clave de la lista de "
                                  "categorías")) for key in keys}
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    category = text_key(SalesLine.product_category)
    chosen = lines.where(
        SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
        or_(*(SalesLine.product_category.is_(None) if text is None else category == text
              for text in texts.values())))
    series = compared_series(session, chosen, category, list(texts.values()), tz, date_from,
                             date_to, granularity,
                             week_start_of(session, access))
    return {key: series[text][2] for key, text in texts.items()}
