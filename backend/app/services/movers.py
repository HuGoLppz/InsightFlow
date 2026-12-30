"""Qué sube y qué baja en cada tienda, para «Hoy» (D131).

- Filas: las categorías con más ventas (D55); si ninguna venta trae categoría, los productos.
- Columnas: todas las tiendas juntas y, si hay más de una, las que más venden.
- «Más ventas» cuenta los dos periodos: así lo que se ha dejado de vender también sale.
- Las cifras son las de las categorías: sin descuentos, que no son de ninguna.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, false, func, or_, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import Company, SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import more_work_memory, most_frequent_forms
from app.services.compare import Compare, compared, rounded
from app.services.indicators import OtherPeriod, check_period
from app.services.places import EVERYWHERE, Place, group_key, text_key
from app.services.products import PRODUCT_TYPES, ranked_names
from app.services.sales import counted_sales_lines

MAX_ROWS = 8
MAX_STORES = 5
LEVELS = (3, 15, 35)            # T58: en % de variación, desde dónde empieza cada tono.
_ZERO = Decimal("0")

DEFINITIONS = texts({
    "movers": "Ventas + anulaciones + devoluciones de cada categoría, frente al otro periodo. Sin "
              "descuentos, que no son de ningún producto. Salen las categorías y las tiendas que más "
              "venden entre los dos periodos.",
    "level": "El color dice cuánto cambia, no si es bueno o malo: desde un 3 %, un 15 % y un 35 %, "
             "más intenso. Cálido es más ventas; frío, menos.",
})


class RowsAre(StrEnum):
    CATEGORY = "category"
    PRODUCT = "product"


@dataclass(frozen=True, slots=True)
class Store:
    key: str
    name: str | None                # None: ventas sin tienda.


@dataclass(frozen=True, slots=True)
class Cell:
    net_sales: Decimal
    previous: Decimal | None        # None: no hay otro periodo.
    change: Decimal | None          # Ahora menos antes (D135).
    change_pct: Decimal | None      # D26: None si antes eran 0 o negativas.
    level: int | None               # De −3 a 3.


@dataclass(frozen=True, slots=True)
class Row:
    key: str
    name: str | None
    cells: list[Cell]               # Todas las tiendas y después cada una.


@dataclass(frozen=True, slots=True)
class CurrencyMovers:
    currency: str
    rows_are: RowsAre
    stores: list[Store]             # Vacía si no hay más que una.
    rows: list[Row]
    more_rows: int
    more_stores: int


@dataclass(frozen=True, slots=True)
class Movers:
    date_from: date
    date_to: date
    comparison: OtherPeriod | None
    by_currency: list[CurrencyMovers]


def level(change_pct: Decimal | None) -> int | None:
    """El tono de una variación, con el decimal que se enseña (T58)."""
    if change_pct is None:
        return None
    shown = rounded(change_pct)
    steps = sum(abs(shown) >= start for start in LEVELS)
    return -steps if shown < 0 else steps


def movers(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
           place: Place = EVERYWHERE, compare: Compare | None = None) -> Movers:
    check_period(date_from, date_to)
    lines = place.limit(counted_sales_lines(access)).where(     # Comprueba el permiso.
        SalesLine.line_type.in_(PRODUCT_TYPES))
    other = compare.period(session, access, date_from, date_to) if compare else None
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    now = _between(date_from, date_to, tz)
    before = _between(other.date_from, other.date_to, tz) if other and other.date_from else None
    more_work_memory(session)
    lines = lines.where(now if before is None else or_(now, before))

    by_category, names, stores = _totals(session, lines, now, before)
    # Sin una sola categoría, por productos.
    without = {currency for currency, found in by_category.items() if set(found) == {None}}
    by_product = _by_product(session, lines, now, before) if without else {}
    blocks = []
    for currency in sorted(by_category):
        rows_are = RowsAre.PRODUCT if currency in without else RowsAre.CATEGORY
        found = by_product.get(currency, {}) if currency in without else by_category[currency]
        blocks.append(_block(currency, rows_are, found, names, stores, before is not None))
    shown = {row.key for block in blocks if block.rows_are is RowsAre.PRODUCT for row in block.rows}
    if shown:
        product_names = _product_names(session, lines, shown)
        blocks = [block if block.rows_are is RowsAre.CATEGORY else CurrencyMovers(
            block.currency, block.rows_are, block.stores,
            [Row(row.key, product_names.get(row.key), row.cells) for row in block.rows],
            block.more_rows, block.more_stores) for block in blocks]
    return Movers(date_from, date_to, other, blocks)


def _between(date_from: date, date_to: date, tz: ZoneInfo):
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    return and_(SalesLine.transaction_date >= start, SalesLine.transaction_date < end)


def _sums(now, before):
    return (func.coalesce(func.sum(case((now, SalesLine.amount))), 0).label("net"),
            func.coalesce(func.sum(case((false() if before is None else before, SalesLine.amount))),
                          0).label("before"))


def _totals(session: Session, lines, now, before):
    """{moneda: {categoría: {tienda: [ahora, antes]}}} y las formas de escribir unas y otras.

    Se agrupa por el texto tal como viene y la clave (D55) se calcula sobre esos pocos grupos."""
    grouped = (lines.with_only_columns(
        SalesLine.currency.label("currency"), SalesLine.product_category.label("category"),
        SalesLine.store.label("store"), *_sums(now, before), func.count().label("times"),
        func.max(SalesLine.transaction_date).label("last"))
        .group_by(SalesLine.currency, SalesLine.product_category, SalesLine.store).subquery("grouped"))
    totals: dict = {}
    forms: dict = {"category": {}, "store": {}}
    for row in session.execute(select(grouped, text_key(grouped.c.category).label("category_key"),
                                      text_key(grouped.c.store).label("store_key"))):
        _add(totals, row.currency, row.category_key, row.store_key, row)
        for kind, key in (("category", row.category_key), ("store", row.store_key)):
            if key is not None:
                form = getattr(row, kind)
                times, last = forms[kind].get((key, form), (0, row.last))
                forms[kind][key, form] = (times + row.times, max(last, row.last))
    names, stores = (most_frequent_forms((key, form, times, last)
                                         for (key, form), (times, last) in seen.items())
                     for seen in forms.values())
    return totals, names, stores


def _by_product(session: Session, lines, now, before) -> dict:
    grouped = (lines.where(SalesLine.product_ref.is_not(None)).with_only_columns(
        SalesLine.currency.label("currency"), SalesLine.product_ref.label("product"),
        SalesLine.store.label("store"), *_sums(now, before))
        .group_by(SalesLine.currency, SalesLine.product_ref, SalesLine.store).subquery("grouped"))
    totals: dict = {}
    for row in session.execute(select(grouped, text_key(grouped.c.store).label("store_key"))):
        _add(totals, row.currency, row.product, row.store_key, row)
    return totals


def _add(totals: dict, currency: str, key, store, row) -> None:
    pair = totals.setdefault(currency, {}).setdefault(key, {}).setdefault(store, [_ZERO, _ZERO])
    pair[0] += row.net
    pair[1] += row.before


def _block(currency: str, rows_are: RowsAre, found: dict, names: dict, store_names: dict,
           is_compared: bool) -> CurrencyMovers:
    def add_up(pairs) -> list[Decimal]:
        pairs = list(pairs)
        return [sum((p[0] for p in pairs), _ZERO), sum((p[1] for p in pairs), _ZERO)]

    def most_sold(totals: dict) -> list:
        # Lo que no tiene ese dato, detrás de los demás si empata.
        return sorted(totals, key=lambda key: (-sum(totals[key]), key is None, key or ""))

    rows = most_sold({key: add_up(by_store.values()) for key, by_store in found.items()})
    seen = {store for by_store in found.values() for store in by_store}
    stores = most_sold({store: add_up(by[store] for by in found.values() if store in by)
                        for store in seen}) if len(seen) > 1 else []

    def cell(pair: list[Decimal]) -> Cell:
        if not is_compared:
            return Cell(pair[0], None, None, None, None)
        both = compared(pair[0], pair[1])
        return Cell(pair[0], pair[1], both.change, both.change_pct, level(both.change_pct))

    products = rows_are is RowsAre.PRODUCT
    return CurrencyMovers(
        currency, rows_are,
        [Store(group_key(store), store_names.get(store)) for store in stores[:MAX_STORES]],
        [Row(key if products else group_key(key), None if products else names.get(key),
             [cell(add_up(found[key].values())),
              *(cell(found[key].get(store, [_ZERO, _ZERO])) for store in stores[:MAX_STORES])])
         for key in rows[:MAX_ROWS]],
        max(len(rows) - MAX_ROWS, 0), max(len(stores) - MAX_STORES, 0))


def _product_names(session: Session, lines, refs: set[str]) -> dict[str, str | None]:
    """El nombre más frecuente de cada código (D35)."""
    ranked = ranked_names(lines.where(SalesLine.product_ref.in_(sorted(refs))))
    return dict(session.execute(
        select(ranked.c.ref, ranked.c.name).where(ranked.c.position == 1)).all())
