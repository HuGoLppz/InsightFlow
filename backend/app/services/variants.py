"""Modelos, y sus tallas y colores (D124).

- El modelo, la talla y el color son los que trae cada línea: nunca se deducen del nombre. Se
  agrupan como las categorías (D55) y sus cifras son las de los productos, sin descuentos (D34).
- Las existencias son las de la última foto (D102), que solo dice códigos. Un código es del
  modelo, la talla y el color con los que se ha vendido alguna vez; si son varios, sus
  existencias no se reparten.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import CodeKind, SalesLine
from app.services import margins, merges, stock
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, most_frequent_forms, share
from app.services.categories import CategorySummary, by_text
from app.services.compare import Compare, Compared, with_other_sum
from app.services.indicators import Granularity, OtherPeriod, week_start_of
from app.services.places import EVERYWHERE, Place, group_key, group_text, text_key
from app.services.products import PRODUCT_TYPES, compared_series
from app.services.sales import counted_sales_lines

_ZERO = Decimal("0")

DEFINITIONS = texts({
    "model": "El modelo que trae cada línea del archivo, sin distinguir mayúsculas ni espacios "
             "sobrantes; se muestra la forma más frecuente. No se deduce del nombre del producto: "
             "las ventas sin ese dato van en «Sin modelo».",
    "net_sales": "Ventas + anulaciones + devoluciones del modelo. Sin descuentos, que no son de "
                 "ningún producto: por eso la suma de los modelos no es la del panel.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
             "líneas no tiene cantidad.",
    "products": "Códigos de producto distintos con alguna línea en el modelo.",
    "share": "Ventas netas del modelo / suma de los modelos de la moneda × 100. Sin porcentaje si "
             "el total es 0 o negativo.",
})
VARIANT_DEFINITIONS = texts({
    "variant": "La talla y el color que trae cada línea del archivo, sin distinguir mayúsculas ni "
               "espacios sobrantes.",
    "net_sales": "Ventas + anulaciones + devoluciones de esa talla y color en el periodo, sin "
                 "descuentos.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
             "líneas no tiene cantidad.",
    "share": "Ventas netas de esa talla y color / ventas netas del modelo × 100.",
    "stock": "Las unidades de la última foto de existencias, sumando los códigos de esa talla y "
             "color; de los filtros, solo cuenta la tienda. Sin dato si sus códigos no están en la "
             "foto o si el mismo código se vende en varias tallas o colores: entonces solo se puede "
             "saber el total del modelo. Lo que no se ha vendido nunca no sale.",
})


@dataclass(frozen=True, slots=True)
class VariantSales:
    size_key: str
    size: str | None                # La forma más frecuente; None, sin ese dato.
    color_key: str
    color: str | None
    products: int
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    stock: Decimal | None
    margin: margins.Margin | None = None


@dataclass(frozen=True, slots=True)
class ModelDetail:
    timezone: str
    date_from: date
    date_to: date
    currency: str
    key: str
    model: str
    net_sales: Decimal
    units: Decimal | None
    stock_date: date | None         # El día de la última foto; None si no hay ninguna.
    stock: Decimal | None
    variants: list[VariantSales]
    granularity: str = Granularity.MONTH.value
    points: list[tuple[date, Decimal]] = field(default_factory=list)
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).
    comparison: OtherPeriod | None = None


def models(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
           place: Place = EVERYWHERE, compare: Compare | None = None) -> CategorySummary:
    """Ventas netas, unidades y códigos de cada modelo del periodo, por moneda. Con la misma
    forma que las categorías: el modelo va en `category`."""
    return by_text(session, SalesLine.product_model, access=access, date_from=date_from,
                   date_to=date_to, place=place, compare=compare)


def detail(session: Session, *, access: CompanyAccess, currency: str, key: str, date_from: date,
           date_to: date, place: Place = EVERYWHERE, granularity: Granularity = Granularity.MONTH,
           compare: Compare | None = None) -> ModelDetail:
    """La evolución de un modelo, y sus tallas y colores, de más a menos ventas netas, con sus
    existencias."""
    wrong = _("el modelo no es válido: usa una clave de la lista de modelos")
    text = group_text(key, wrong)
    if text is None:                    # «Sin modelo» no es ninguno.
        raise ValueError(wrong)
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    size, color = text_key(SalesLine.product_size), text_key(SalesLine.product_color)
    model = text_key(SalesLine.product_model)
    ever = counted_sales_lines(access).where(SalesLine.line_type.in_(PRODUCT_TYPES), model == text)
    without_quantity = func.count().filter(SalesLine.quantity.is_(None))
    rows = {(row.size, row.color): row for row in session.execute(
        lines.where(SalesLine.line_type.in_(PRODUCT_TYPES), model == text,
                    SalesLine.currency == currency)
        .with_only_columns(
            size.label("size"), color.label("color"),
            func.count(SalesLine.product_ref.distinct()).label("products"),
            func.sum(SalesLine.amount).label("net"),
            case((without_quantity > 0, None), else_=func.sum(SalesLine.quantity)).label("units"),
            *margins.line_columns())
        .group_by(size, color))}

    # Los nombres y los códigos, de toda la historia: también los de lo que ahora no se vende.
    forms = session.execute(ever.with_only_columns(
        SalesLine.product_model, size.label("size_text"), SalesLine.product_size,
        color.label("color_text"), SalesLine.product_color, func.count().label("times"),
        func.max(SalesLine.transaction_date).label("last"))
        .group_by(SalesLine.product_model, size, SalesLine.product_size, color,
                  SalesLine.product_color)).all()
    name = _names((text, f.product_model, f.times, f.last) for f in forms).get(text, text)
    sizes = _names((f.size_text, f.product_size, f.times, f.last) for f in forms)
    colors = _names((f.color_text, f.product_color, f.times, f.last) for f in forms)
    stock_date, total, by_variant = _stock(session, access, ever, text, size, color, place)

    with_margin = margins.has_costs(session, access)
    net = sum((row.net for row in rows.values()), _ZERO)
    variants = []
    for found in rows.keys() | {v for v, quantity in by_variant.items() if quantity}:
        row = rows.get(found)
        variants.append(VariantSales(
            group_key(found[0]), sizes.get(found[0]), group_key(found[1]), colors.get(found[1]),
            row.products if row else 0, row.net if row else _ZERO, row.units if row else _ZERO,
            share(row.net if row else _ZERO, net), by_variant.get(found),
            (margins.margin_of(row.net, row.costed_net, row.cost, row.costed_lines) if row
             else margins.margin_of(_ZERO, _ZERO, _ZERO, 0)) if with_margin else None))
    variants.sort(key=lambda v: (-v.net_sales, v.size is None, v.size_key, v.color is None,
                                 v.color_key))
    units = (None if any(row.units is None for row in rows.values())
             else sum((row.units for row in rows.values()), _ZERO))

    def mine(found):
        return found.where(SalesLine.line_type.in_(PRODUCT_TYPES), model == text,
                           SalesLine.currency == currency)

    points = compared_series(session, mine(lines), model, [text], tz, date_from, date_to,
                             granularity, week_start_of(session, access))[text][2]
    other, change = with_other_sum(
        session, access, compare, date_from, date_to, net,
        lambda start, end: session.scalar(
            mine(lines_in_period(session, access, start, end, place)[1])
            .with_only_columns(func.sum(SalesLine.amount))) or _ZERO)
    return ModelDetail(tz.key, date_from, date_to, currency, key, name, net, units, stock_date,
                       total, variants, granularity.value, points, change, other)


def _names(forms) -> dict:
    """La forma más frecuente de cada texto agrupado, sumando sus repeticiones."""
    added: dict = {}
    for group, form, times, last in forms:
        if form is not None:
            before = added.get((group, form), (0, last))
            added[group, form] = (before[0] + times, max(before[1], last))
    return most_frequent_forms((*found, *seen) for found, seen in added.items())


def _stock(session: Session, access: CompanyAccess, ever, text: str, size, color,
           place: Place) -> tuple[date | None, Decimal | None, dict]:
    """El día de la foto, las existencias del modelo y las de cada (talla, color)."""
    day, quantities = stock.current_quantities(session, access=access, store=place.store)
    if day is None:
        return None, None, {}
    variants_of: dict[str, set] = defaultdict(set)
    for ref, *variant in session.execute(
            ever.where(SalesLine.product_ref.is_not(None))
            .with_only_columns(SalesLine.product_ref, size, color).distinct()):
        variants_of[ref].add(tuple(variant))
    # Un código que se ha vendido en varios modelos no es de ninguno.
    model = text_key(SalesLine.product_model)
    elsewhere = set(session.scalars(
        counted_sales_lines(access)
        .where(SalesLine.line_type.in_(PRODUCT_TYPES),
               merges.is_one_of(session, access, CodeKind.PRODUCT, list(variants_of)),
               model != text)
        .with_only_columns(SalesLine.product_ref).distinct())) if variants_of else set()
    total: Decimal | None = None
    by_variant: dict = {}
    shared = set()
    for ref, variants in variants_of.items():
        if ref in elsewhere:
            shared |= variants
            continue
        quantity = quantities.get(ref)
        if quantity is not None:
            total = (total or _ZERO) + quantity
        if len(variants) > 1:
            shared |= variants
        elif quantity is not None:
            variant = next(iter(variants))
            by_variant[variant] = by_variant.get(variant, _ZERO) + quantity
    return day, total, {v: q for v, q in by_variant.items() if v not in shared}
