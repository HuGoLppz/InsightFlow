"""Existencias (D102): las fotos que se suben y lo que dicen junto a las ventas.

- La foto actual es la última confirmada. Se conservan las `KEEP` últimas.
- Todo se calcula con las ventas de los `WINDOW_DAYS` días anteriores a la fecha de la foto
  (sin contarlo), en la zona de la empresa; con menos historia, con los días que haya, y con
  menos de `MIN_HISTORY_DAYS`, ni cobertura, ni porcentaje vendido, ni parados.
- El coste por unidad es el del archivo y, sin él, el último conocido de las ventas (D79). Los
  valores nunca se suman entre monedas (D24).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import CodeKind, Company, SalesLine, StockItem, StockSnapshot, User
from app.services import activity, merges, saved_results, stock_file
from app.services.access import CompanyAccess, Permission
from app.services.activity import Action
from app.services.analysis import lines_in_period
from app.services.errors import Conflict, NotFound
from app.services.imports.canonical import LineType
from app.services.indicators import UNIT_TYPES
from app.services.places import EVERYWHERE, Place, group_key, group_text, text_key
from app.services.sales import counted_sales_lines

KEEP = 12
MAX_KEY_ERRORS = Decimal("0.05")      # Filas que no se leen y aun así se guarda, con una clave.
WINDOW_DAYS = 90
MIN_HISTORY_DAYS = 30
DEFAULT_COVERAGE_DAYS = 14
FALLBACK_CURRENCY = "EUR"
_MONEY = Decimal("0.0001")

DEFINITIONS = texts({
    "value": "Existencias × coste por unidad, con el coste del archivo o, si no lo trae, el último "
             "conocido de las ventas del producto. Las cantidades negativas no cuentan y cada moneda "
             "va por separado.",
    "stopped": "Hay existencias y no se ha vendido ninguna unidad en los 90 días anteriores a la "
               "fecha de la foto.",
    "coverage": "Existencias ÷ (unidades netas vendidas en esos 90 días ÷ 90): para cuántos días "
                "hay a ese ritmo.",
    "sell_through": "Unidades vendidas en 90 días ÷ (vendidas + existencias) × 100.",
    "short_history": "Con menos de 90 días de ventas antes de la foto se usan los días que haya; con "
                     "menos de 30 no se calcula.",
    "missing": "Productos con ventas en esos 90 días que no están en el archivo.",
})


class SnapshotNotFound(NotFound):
    def __init__(self) -> None:
        super().__init__(_("Esa foto de existencias no existe."))


@dataclass(frozen=True, slots=True)
class Snapshot:
    id: uuid.UUID
    snapshot_date: date
    filename: str
    currency: str
    created_at: datetime
    created_by: str | None
    uploaded_with_key: str | None = None


@dataclass(slots=True)
class Item:
    product_ref: str
    product_name: str | None
    category: str | None
    category_key: str
    quantity: Decimal
    unit_cost: Decimal | None = None
    currency: str | None = None
    cost_source: str | None = None          # "file" o "sales".
    value: Decimal | None = None
    units_sold: Decimal | None = None       # None si alguna línea no tiene cantidad.
    coverage_days: Decimal | None = None
    sell_through: Decimal | None = None
    stopped: bool = False
    running_out: bool = False
    negative: bool = False
    last_sale_date: date | None = None
    days_without_sale: int | None = None
    never_sold: bool = False


@dataclass(frozen=True, slots=True)
class Missing:
    product_ref: str
    product_name: str | None
    category: str | None
    units_sold: Decimal | None


@dataclass(frozen=True, slots=True)
class Money:
    currency: str
    value: Decimal


@dataclass(frozen=True, slots=True)
class Choice:
    key: str
    name: str | None


@dataclass
class View:
    coverage_days: int
    snapshot: Snapshot | None = None
    history_days: int = 0
    days_used: int | None = None
    last_sale_date: date | None = None
    sales_behind: bool = False
    stores: list[Choice] = field(default_factory=list)
    categories: list[Choice] = field(default_factory=list)
    products: int = 0
    units: Decimal = Decimal("0")
    value: list[Money] = field(default_factory=list)
    stopped_value: list[Money] = field(default_factory=list)
    stopped_products: int = 0
    negative_products: int = 0
    products_without_value: int = 0
    costs_from_sales: int = 0
    items: list[Item] = field(default_factory=list)
    missing: list[Missing] = field(default_factory=list)


# --- Fotos ------------------------------------------------------------------------

def today(session: Session, company_id: uuid.UUID) -> date:
    return datetime.now(ZoneInfo(session.get(Company, company_id).timezone)).date()


def _snapshots(session: Session, access: CompanyAccess, limit: int = KEEP) -> list[Snapshot]:
    """Las fotos, la actual primero."""
    rows = session.execute(
        select(StockSnapshot.id, StockSnapshot.snapshot_date, StockSnapshot.filename,
               StockSnapshot.currency, StockSnapshot.created_at, User.display_name,
               StockSnapshot.uploaded_with_key)
        .outerjoin(User, User.id == StockSnapshot.created_by)
        .where(StockSnapshot.company_id == access.company_id)
        .order_by(StockSnapshot.created_at.desc(), StockSnapshot.id.desc()).limit(limit))
    return [Snapshot(*row) for row in rows]


def current_quantities(session: Session, *, access: CompanyAccess, store: str | None = None,
                       ) -> tuple[date | None, dict[str, Decimal]]:
    """El día de la última foto y las unidades de cada código, con los unidos juntos (D118); con
    `store`, solo las de esa tienda."""
    access.require(Permission.VIEW)
    current = _snapshots(session, access, limit=1)
    if not current:
        return None, {}
    query = select(StockItem.product_ref, StockItem.quantity).where(
        StockItem.company_id == access.company_id, StockItem.snapshot_id == current[0].id)
    if store is not None:
        query = query.where(StockItem.store_key == store)
    mains = merges.all_mains(session, access, CodeKind.PRODUCT)
    found: dict[str, Decimal] = {}
    for ref, quantity in session.execute(query):
        main = mains.get(ref, ref)
        found[main] = found.get(main, Decimal("0")) + quantity
    return current[0].snapshot_date, found


def list_snapshots(session: Session, *, access: CompanyAccess) -> list[Snapshot]:
    access.require(Permission.VIEW)
    return _snapshots(session, access)


def remembered(session: Session, *, access: CompanyAccess) -> dict:
    """Cómo se leyó la última foto, o {}."""
    access.require(Permission.IMPORT)
    return session.scalar(
        select(StockSnapshot.reading).where(StockSnapshot.company_id == access.company_id)
        .order_by(StockSnapshot.created_at.desc(), StockSnapshot.id.desc()).limit(1)) or {}


def default_currency(session: Session, *, access: CompanyAccess) -> str:
    """La moneda con más líneas de venta."""
    found = session.execute(
        counted_sales_lines(access).with_only_columns(SalesLine.currency)
        .group_by(SalesLine.currency)
        .order_by(func.count().desc(), SalesLine.currency).limit(1)).first()
    return found[0] if found else FALLBACK_CURRENCY


def save(session: Session, *, access: CompanyAccess, filename: str, snapshot_date: date,
         currency: str, options: stock_file.Options, parsed: stock_file.Parsed,
         key_name: str | None = None) -> Snapshot:
    """Guarda la foto, que pasa a ser la actual, y borra las que sobran. Hace commit."""
    access.require(Permission.IMPORT)
    if snapshot_date > today(session, access.company_id):
        raise ValueError(_("la fecha de la foto no puede ser futura"))
    _lock(session, access.company_id)
    reading = {"columns": {k: v for k, v in options.columns.items() if v},
               "decimal_separator": options.decimal_separator}
    snapshot = StockSnapshot(company_id=access.company_id, created_by=access.user_id,
                             snapshot_date=snapshot_date, filename=filename, currency=currency,
                             reading=reading, uploaded_with_key=key_name)
    session.add(snapshot)
    session.flush()
    session.add_all(StockItem(snapshot_id=snapshot.id, company_id=access.company_id, store_key=key,
                              product_ref=ref, store=item.store, product_name=item.product_name,
                              quantity=item.quantity, unit_cost=item.unit_cost)
                    for (key, ref), item in parsed.items.items())
    session.flush()
    old = (select(StockSnapshot.id).where(StockSnapshot.company_id == access.company_id)
           .order_by(StockSnapshot.created_at.desc(), StockSnapshot.id.desc()).offset(KEEP))
    session.execute(delete(StockSnapshot).where(StockSnapshot.company_id == access.company_id,
                                                StockSnapshot.id.in_(old)))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.STOCK_UPLOADED, target=filename, detail=snapshot_date.isoformat())
    saved_results.forget(session, access.company_id)
    snapshot_id = snapshot.id
    session.commit()
    return next(s for s in _snapshots(session, access) if s.id == snapshot_id)


def reading_for_key(session: Session, *, access: CompanyAccess) -> tuple[stock_file.Options, str]:
    """Cómo leer el archivo que sube un programa (D140) y su moneda: como la última foto."""
    before = remembered(session, access=access)
    if not before.get("columns"):
        raise Conflict(_("sube antes unas existencias desde la aplicación: así se sabe qué es cada columna"))
    return stock_file.Options(columns=before["columns"],
                              decimal_separator=before.get("decimal_separator")), _snapshots(session, access, limit=1)[0].currency


def check_for_key(parsed: stock_file.Parsed) -> None:
    """Sin nadie que lo mire, una foto a la que le faltan productos engañaría."""
    if parsed.rows_with_errors > parsed.rows * MAX_KEY_ERRORS:
        raise ValueError(_("{errors} filas de {rows} no se pueden leer: no se ha guardado nada. Súbelo "
                           "desde la aplicación para ver por qué", errors=parsed.rows_with_errors,
                           rows=parsed.rows))


def remove(session: Session, *, access: CompanyAccess, snapshot_id: uuid.UUID) -> None:
    """Borra una foto (quien puede revertir cargas). Hace commit."""
    access.require(Permission.REVERT)
    _lock(session, access.company_id)
    snapshot = session.scalar(select(StockSnapshot).where(
        StockSnapshot.company_id == access.company_id, StockSnapshot.id == snapshot_id))
    if snapshot is None:
        raise SnapshotNotFound()
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.STOCK_DELETED, target=snapshot.filename,
                    detail=snapshot.snapshot_date.isoformat())
    session.delete(snapshot)
    saved_results.forget(session, access.company_id)
    session.commit()


def _lock(session: Session, company_id: uuid.UUID) -> None:
    session.execute(select(func.pg_advisory_xact_lock(
        func.hashtextextended(f"stock:{company_id}", 0))))


# --- La pantalla ------------------------------------------------------------------

def view(session: Session, *, access: CompanyAccess, coverage_days: int = DEFAULT_COVERAGE_DAYS,
         category: str | None = None, place: Place = EVERYWHERE) -> View:
    """Lo de la foto actual, por producto. De los filtros del lugar solo vale la tienda."""
    access.require(Permission.VIEW)
    if (place.country, place.channel, place.seller) != (None, None, None):
        raise ValueError(_("las existencias solo se filtran por tienda"))
    if category is not None:
        group_text(category, _("la categoría no es válida: usa una clave de la lista de categorías"))
    result = View(coverage_days=coverage_days)
    current = _snapshots(session, access, limit=1)
    if not current:
        return result
    snapshot = result.snapshot = current[0]
    day = snapshot.snapshot_date
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)

    rows = list(session.scalars(
        select(StockItem).where(StockItem.company_id == access.company_id,
                                StockItem.snapshot_id == snapshot.id)
        .order_by(StockItem.store_key, StockItem.product_ref)))
    stores = {r.store_key: r.store for r in rows if r.store is not None}
    result.stores = [Choice(key, name) for key, name in sorted(stores.items())]
    if place.store is not None:
        rows = [r for r in rows if r.store_key == place.store]

    local = func.timezone(tz.key, SalesLine.transaction_date)
    sales = counted_sales_lines(access).where(SalesLine.line_type == LineType.SALE)
    first, last = session.execute(sales.with_only_columns(func.min(local), func.max(local))).one()
    result.last_sale_date = last.date() if last else None
    result.history_days = max((day - first.date()).days, 0) if first else 0
    days = min(result.history_days, WINDOW_DAYS)
    result.days_used = days if days >= MIN_HISTORY_DAYS else None
    result.sales_behind = (result.last_sale_date is None
                           or result.last_sale_date < day - timedelta(days=1))

    # Unidades de los 90 días anteriores a la foto, en la misma tienda que las existencias.
    _tz, window = lines_in_period(session, access, day - timedelta(days=WINDOW_DAYS),
                                day - timedelta(days=1), place)
    sold = {}
    for ref, units, unknown, count in session.execute(
            window.where(SalesLine.line_type.in_(UNIT_TYPES), SalesLine.product_ref.is_not(None))
            .with_only_columns(SalesLine.product_ref, func.sum(SalesLine.quantity),
                               func.count().filter(SalesLine.quantity.is_(None)),
                               func.count().filter(SalesLine.line_type == LineType.SALE))
            .group_by(SalesLine.product_ref)):
        sold[ref] = (None if unknown else units, count)
    before = place.limit(sales).where(
        SalesLine.transaction_date < datetime.combine(day, time.min, tzinfo=tz),
        SalesLine.product_ref.is_not(None))
    last_sales = {ref: moment.date() for ref, moment in session.execute(
        before.with_only_columns(SalesLine.product_ref, func.max(local))
        .group_by(SalesLine.product_ref))}

    names, categories = _descriptions(session, access)
    costs = _last_costs(session, access,
                        datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz))

    grouped: dict[str, list[StockItem]] = {}
    mains = merges.all_mains(session, access, CodeKind.PRODUCT)     # D118.
    for row in rows:
        grouped.setdefault(mains.get(row.product_ref, row.product_ref), []).append(row)
    items = []
    for ref, parts in sorted(grouped.items()):
        category_key, category_name = categories.get(ref, ("none", None))
        item = Item(product_ref=ref,
                    product_name=next((p.product_name for p in parts if p.product_name), None)
                    or names.get(ref),
                    category=category_name, category_key=category_key,
                    quantity=sum((p.quantity for p in parts), Decimal("0")))
        _cost(item, parts, costs.get(ref), snapshot.currency)
        _rate(item, sold.get(ref, (Decimal("0"), 0)), result.days_used, coverage_days)
        item.last_sale_date = last_sales.get(ref)
        item.never_sold = item.last_sale_date is None
        if item.last_sale_date is not None:
            item.days_without_sale = (day - item.last_sale_date).days
        items.append(item)

    missing = []
    for ref, (units, count) in sorted(sold.items()):
        if ref not in grouped and count and (units is None or units > 0):
            category_key, category_name = categories.get(ref, ("none", None))
            missing.append((category_key, Missing(ref, names.get(ref), category_name, units)))

    keys = {i.category_key: i.category for i in items} | {k: m.category for k, m in missing}
    result.categories = [Choice(k, n) for k, n in
                         sorted(keys.items(), key=lambda c: (c[1] is None, (c[1] or "").lower()))]
    if category is not None:
        items = [i for i in items if i.category_key == category]
        missing = [(k, m) for k, m in missing if k == category]
    result.items = items
    result.missing = sorted((m for _total, m in missing),
                            key=lambda m: (-(m.units_sold or 0), m.product_ref))
    _totals(result)
    return result


def _cost(item: Item, parts: list[StockItem], from_sales, currency: str) -> None:
    item.negative = item.quantity < 0
    costed = [p for p in parts if p.unit_cost is not None]
    if costed:
        weight = sum(max(p.quantity, Decimal("0")) for p in costed)
        unit = (sum(p.unit_cost * max(p.quantity, Decimal("0")) for p in costed) / weight
                if weight else costed[-1].unit_cost)
        item.unit_cost, item.currency, item.cost_source = (
            unit.quantize(_MONEY, ROUND_HALF_UP), currency, "file")
    elif from_sales is not None:
        item.unit_cost, item.currency = from_sales
        item.cost_source = "sales"
    if item.unit_cost is not None and not item.negative:
        item.value = (item.quantity * item.unit_cost).quantize(_MONEY, ROUND_HALF_UP)


def _rate(item: Item, sold: tuple[Decimal | None, int], days: int | None,
          coverage_days: int) -> None:
    """Parado, cobertura y porcentaje vendido; sin historia bastante, nada."""
    units, count = sold
    item.units_sold = units
    if days is None or item.negative or (units is None and count):
        return
    if not count or units <= 0:
        item.stopped = item.quantity > 0
        if item.quantity > 0:
            item.sell_through = Decimal("0.0")
        return
    coverage = item.quantity * days / units
    item.coverage_days = coverage.quantize(Decimal("0.1"), ROUND_HALF_UP)
    item.running_out = coverage < coverage_days
    item.sell_through = (units * 100 / (units + item.quantity)).quantize(Decimal("0.1"),
                                                                         ROUND_HALF_UP)


def _totals(result: View) -> None:
    values: dict[str, Decimal] = {}
    stopped: dict[str, Decimal] = {}
    for item in result.items:
        result.products += 1
        result.units += max(item.quantity, Decimal("0"))
        result.negative_products += item.negative
        result.stopped_products += item.stopped
        result.products_without_value += item.value is None and not item.negative
        result.costs_from_sales += item.cost_source == "sales" and item.value is not None
        if item.value is not None:
            values[item.currency] = values.get(item.currency, Decimal("0")) + item.value
            if item.stopped:
                stopped[item.currency] = stopped.get(item.currency, Decimal("0")) + item.value
    result.value = [Money(c, v) for c, v in sorted(values.items())]
    result.stopped_value = [Money(c, v) for c, v in sorted(stopped.items())]


def _descriptions(session: Session, access: CompanyAccess):
    """De las ventas, por código: el nombre y la categoría más frecuentes (D35)."""
    category = text_key(SalesLine.product_category)
    rows = session.execute(
        counted_sales_lines(access).where(SalesLine.product_ref.is_not(None))
        .with_only_columns(SalesLine.product_ref, SalesLine.product_name, category,
                           func.min(SalesLine.product_category), func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(SalesLine.product_ref, SalesLine.product_name, category))
    names: dict[str, dict] = {}
    groups: dict[str, dict] = {}
    for ref, name, key, written, count, latest in rows:
        for found, value in ((names, name), (groups, None if key is None else (key, written))):
            if value is not None:
                before = found.setdefault(ref, {}).get(value, (0, latest))
                found[ref][value] = (before[0] + count, max(before[1], latest))

    def best(values: dict):
        return min(values, key=lambda v: (-values[v][0], -values[v][1].timestamp(), v))

    categories = {ref: best(values) for ref, values in groups.items()}
    return ({ref: best(values) for ref, values in names.items()},
            {ref: (group_key(key), written.strip()) for ref, (key, written) in categories.items()})


def _last_costs(session: Session, access: CompanyAccess, until: datetime) -> dict:
    """Por código, (coste por unidad, moneda) de su última venta con coste (D79)."""
    rows = session.execute(
        counted_sales_lines(access)
        .where(SalesLine.line_type == LineType.SALE, SalesLine.product_ref.is_not(None),
               SalesLine.cost_amount.is_not(None), SalesLine.quantity != 0,
               SalesLine.transaction_date < until)
        .with_only_columns(SalesLine.product_ref, SalesLine.cost_amount, SalesLine.quantity,
                           SalesLine.currency)
        .ext(distinct_on(SalesLine.product_ref))
        .order_by(SalesLine.product_ref, SalesLine.transaction_date.desc(), SalesLine.id.desc()))
    return {ref: (abs(cost / quantity).quantize(_MONEY, ROUND_HALF_UP), currency)
            for ref, cost, quantity, currency in rows}
