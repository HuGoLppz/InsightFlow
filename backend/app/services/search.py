"""El buscador de clientes, productos y pedidos, y el detalle de un pedido (D87).

Se usa mientras se teclea, así que no recorre las líneas: lee `search_entries`, que la base de
datos mantiene al insertar o borrar líneas (como los totales de la tarea E2). Solo cuentan las
cargas confirmadas (D23).

Un código unido a otro (D118) se encuentra por el suyo y por su nombre, y sale el principal.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Select, func, not_, or_, select
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import BatchStatus, Company, ImportBatch, MergedCode, SalesLine, SearchEntry
from app.services.access import CompanyAccess, Permission
from app.services.errors import NotFound
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.sales import counted_sales_lines

MIN_CHARS = 2
RESULTS = 5

# Columnas de `entries`: el código que traía el archivo y con el que cuenta (D118).
ORIGINAL = SearchEntry.code
MAIN = func.coalesce(MergedCode.main_code, SearchEntry.code)
NAME, LINES, LAST_AT = SearchEntry.name, SearchEntry.lines, SearchEntry.last_at


@dataclass(frozen=True, slots=True)
class CustomerHit:
    customer_ref: str
    currency: str               # Una en la que ha comprado: la ficha deja cambiarla.


@dataclass(frozen=True, slots=True)
class ProductHit:
    product_ref: str
    product_name: str | None    # El más frecuente y, en el empate, el más reciente (D35).
    currency: str


@dataclass(frozen=True, slots=True)
class OrderHit:
    document_id: str
    loads: int                  # En cuántas cargas hay un pedido con ese número.


@dataclass(frozen=True, slots=True)
class SearchResults:
    customers: list[CustomerHit]
    products: list[ProductHit]
    orders: list[OrderHit]


@dataclass(frozen=True, slots=True)
class OrderLine:
    source_row_number: int
    date: date
    line_type: LineType
    product_ref: str | None
    product_name: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    amount: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class OrderTotals:
    currency: str
    net_sales: Decimal          # Ventas netas (D1).
    other: Decimal              # Envíos, comisiones y demás líneas que no son ventas netas.


@dataclass(frozen=True, slots=True)
class OrderLoad:
    """El pedido tal como viene en una carga. Las cargas no se mezclan."""
    batch_id: object
    file_name: str
    confirmed_at: datetime
    date: date                  # La de su primera venta.
    customers: list[str]
    lines: list[OrderLine]
    totals: list[OrderTotals]


@dataclass(frozen=True, slots=True)
class Order:
    number: str
    loads: list[OrderLoad]


def search(session: Session, *, access: CompanyAccess, q: str) -> SearchResults:
    """Hasta cinco de cada cosa que contengan `q`, sin distinguir mayúsculas; primero, los que
    empiezan por ello."""
    text = q.strip().lower()
    if len(text) < MIN_CHARS:
        raise ValueError(_("escribe al menos {chars} caracteres para buscar", chars=MIN_CHARS))
    access.require(Permission.VIEW)
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    def like(column, pattern: str):
        return func.lower(column).like(pattern, escape="\\")

    def matches(kind: str, *columns, extra) -> Select:
        starts = func.bool_or(or_(*(like(c, f"{escaped}%") for c in columns)))
        return (entries(access, kind)
                .with_only_columns(MAIN.label("code"), *extra)
                .where(or_(*(like(c, f"%{escaped}%") for c in columns)))
                .group_by(MAIN)
                .order_by(not_(starts), func.lower(MAIN), MAIN)
                .limit(RESULTS))

    currency = func.min(SearchEntry.currency).label("currency")
    customers = session.execute(matches("customer", SearchEntry.code, extra=[currency])).all()
    products = session.execute(
        matches("product", SearchEntry.code, SearchEntry.name, extra=[currency])).all()
    orders = session.execute(matches(
        "order", SearchEntry.code,
        extra=[func.count(SearchEntry.import_batch_id.distinct()).label("loads")])).all()
    names = product_names(session, access, [p.code for p in products])
    return SearchResults(
        [CustomerHit(c.code, c.currency) for c in customers],
        [ProductHit(p.code, names.get(p.code), p.currency) for p in products],
        [OrderHit(o.code, o.loads) for o in orders])


def order(session: Session, *, access: CompanyAccess, number: str) -> Order:
    """Las líneas de un número de pedido en cada carga confirmada en la que hay una venta con él."""
    lines = counted_sales_lines(access)         # Comprueba el permiso.
    rows = session.execute(
        lines.where(SalesLine.document_id == number)
        .add_columns(ImportBatch.source_filename, ImportBatch.confirmed_at)
        .order_by(ImportBatch.confirmed_at, ImportBatch.id, SalesLine.source_row_number,
                  SalesLine.row_part)).all()
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    by_batch: dict = {}
    for line, file_name, confirmed_at in rows:
        by_batch.setdefault((line.import_batch_id, file_name, confirmed_at), []).append(line)
    loads = [_load(tz, batch_id, file_name, confirmed_at, found)
             for (batch_id, file_name, confirmed_at), found in by_batch.items()
             if any(line.line_type == LineType.SALE for line in found)]
    if not loads:
        raise NotFound(_("No hay ningún pedido de ventas confirmadas con ese número."))
    return Order(number, loads)


def _load(tz: ZoneInfo, batch_id, file_name: str, confirmed_at: datetime,
          lines: list[SalesLine]) -> OrderLoad:
    def day(line: SalesLine) -> date:
        return line.transaction_date.astimezone(tz).date()

    totals = []
    for currency in sorted({line.currency for line in lines}):
        mine = [line for line in lines if line.currency == currency]
        net = sum((l.amount for l in mine if l.line_type in NET_SALES_TYPES), Decimal("0"))
        totals.append(OrderTotals(currency, net, sum((l.amount for l in mine), Decimal("0")) - net))
    return OrderLoad(
        batch_id, file_name, confirmed_at,
        min(day(line) for line in lines if line.line_type == LineType.SALE),
        sorted({line.customer_ref for line in lines if line.customer_ref is not None}),
        [OrderLine(l.source_row_number, day(l), l.line_type, l.product_ref, l.product_name,
                   l.quantity, l.unit_price, l.amount, l.currency) for l in lines],
        totals)


def entries(access: CompanyAccess, kind: str) -> Select:
    """Los clientes, productos o pedidos de las cargas confirmadas, con sus uniones (D118)."""
    access.require(Permission.VIEW)
    return (select(SearchEntry)
            .outerjoin(MergedCode, (MergedCode.company_id == SearchEntry.company_id)
                       & (MergedCode.kind == SearchEntry.kind)
                       & (MergedCode.code == SearchEntry.code))
            .join(ImportBatch, (ImportBatch.id == SearchEntry.import_batch_id)
                  & (ImportBatch.company_id == SearchEntry.company_id))
            .where(SearchEntry.company_id == access.company_id, SearchEntry.kind == kind,
                   ImportBatch.status == BatchStatus.CONFIRMED))


def product_names(session: Session, access: CompanyAccess, codes: list[str],
                  by=MAIN) -> dict[str, str]:
    """El nombre de cada producto (D35), con todos los códigos que reúne; con `by=ORIGINAL`, el
    que tenía cada código por su cuenta."""
    rows = session.execute(
        entries(access, "product")
        .with_only_columns(by, SearchEntry.name)
        .where(by.in_(codes), SearchEntry.name != "")
        .group_by(by, SearchEntry.name)
        .order_by(by, func.sum(SearchEntry.lines).desc(),
                  func.max(SearchEntry.last_at).desc(), SearchEntry.name)).all()
    names: dict[str, str] = {}
    for code, name in rows:
        names.setdefault(code, name)
    return names
