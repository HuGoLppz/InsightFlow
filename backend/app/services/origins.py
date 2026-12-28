"""Ventas por tienda, canal, vendedor (D80), proveedor, marca (D105) y forma de pago (D106).

Todas son lo mismo: un texto opcional de cada línea, que se guarda como venía y se
agrupa sin distinguir mayúsculas ni espacios sobrantes (D55). Las ventas sin ese dato van
aparte («Sin tienda»…) y nunca se reparten.

Como en los países, cuentan todas las líneas de las ventas netas (D1), también los
descuentos: la suma de los grupos es la del panel. Las claves de cada grupo («label:<texto>»
o «none») sirven para filtrar cualquier análisis (`Place`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import BatchStatus, ImportBatch, SalesLine
from app.services import margins
from app.services.access import CompanyAccess, Permission
from app.services.analysis import lines_in_period, most_frequent_forms, share
from app.services.compare import Compare, Compared, with_other_period
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, UNIT_TYPES, OtherPeriod
from app.services.places import EVERYWHERE, NO_TEXT, Dimension, Place, group_key, text_key
from app.services.sales import counted_sales_lines

# Frases enteras para cada dato: en otro idioma cambian el género y el orden.
_ORIGIN = {
    Dimension.STORE: N_("Lo que dice el archivo en cada línea sobre la tienda, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin tienda»: no se reparten."),
    Dimension.CHANNEL: N_("Lo que dice el archivo en cada línea sobre el canal, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin canal»: no se reparten."),
    Dimension.SELLER: N_("Lo que dice el archivo en cada línea sobre el vendedor, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin vendedor»: no se reparten."),
    Dimension.SUPPLIER: N_("Lo que dice el archivo en cada línea sobre el proveedor, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin proveedor»: no se reparten."),
    Dimension.BRAND: N_("Lo que dice el archivo en cada línea sobre la marca, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin marca»: no se reparten."),
    Dimension.PAYMENT_METHOD: N_("Lo que dice el archivo en cada línea sobre la forma de pago, sin distinguir mayúsculas ni "
                    "espacios sobrantes; se muestra la forma más frecuente. Las ventas sin ese dato "
                    "van aparte, en «Sin forma de pago»: no se reparten."),
}
_SHARE = {
    Dimension.STORE: N_("Ventas netas de cada tienda / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
    Dimension.CHANNEL: N_("Ventas netas de cada canal / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
    Dimension.SELLER: N_("Ventas netas de cada vendedor / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
    Dimension.SUPPLIER: N_("Ventas netas de cada proveedor / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
    Dimension.BRAND: N_("Ventas netas de cada marca / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
    Dimension.PAYMENT_METHOD: N_("Ventas netas de cada forma de pago / ventas netas de la moneda × 100. Sin porcentaje si el "
                    "total es 0 o negativo."),
}


def definitions(dimension: Dimension) -> dict[str, str]:
    """Cómo se calcula cada cifra de la lista, para enseñarlo con los datos."""
    texts = {
        "origin": _(_ORIGIN[dimension]),
        "net_sales": _("Ventas + anulaciones + devoluciones + descuentos, como en el panel: la "
                     "suma de todos es el total de la moneda."),
        "share": _(_SHARE[dimension]),
        "orders": _("Documentos distintos con al menos una venta. Sin dato si alguna venta no tiene "
                  "número de documento."),
        "units": _("Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
                 "líneas no tiene cantidad."),
        "average_order_value": _("Ventas netas entre pedidos. Sin dato si no hay pedidos o no se "
                               "pueden contar."),
        "customers": _("Clientes identificados con al menos una venta."),
    }
    if dimension is Dimension.PAYMENT_METHOD:
        texts["not_cash"] = (_("Son ventas netas, no el dinero cobrado: van sin envíos y, si el archivo "
                             "lo permite, sin impuestos. No sirven para cuadrar la caja ni el banco."))
    return texts


@dataclass(frozen=True, slots=True)
class OriginSales:
    key: str
    name: str | None                # La forma más frecuente del texto; None, sin ese dato.
    net_sales: Decimal
    share_pct: Decimal | None
    orders: int | None
    units: Decimal | None
    average_order_value: Decimal | None
    customers: int
    margin: margins.Margin | None = None
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class CurrencyOrigins:
    currency: str
    net_sales: Decimal
    origins: list[OriginSales]
    margin: margins.Margin | None = None
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


@dataclass(frozen=True, slots=True)
class OriginSummary:
    timezone: str
    date_from: date
    date_to: date
    dimension: Dimension
    by_currency: list[CurrencyOrigins]
    comparison: OtherPeriod | None = None


@dataclass(frozen=True, slots=True)
class OriginValue:
    key: str
    name: str | None


@dataclass(frozen=True, slots=True)
class DimensionValues:
    dimension: Dimension
    values: list[OriginValue]


def summary(session: Session, *, access: CompanyAccess, dimension: Dimension, date_from: date,
            date_to: date, place: Place = EVERYWHERE,
            compare: Compare | None = None) -> OriginSummary:
    """Las ventas de cada valor de una dimensión en el periodo, por moneda, de más a menos."""
    return with_other_period(
        session, access, compare, date_from, date_to,
        lambda start, end: _summary(session, access, dimension, start, end, place),
        rows="origins", key=lambda o: o.key,
        empty_row={"share_pct": None, "orders": 0, "units": Decimal("0"),
                   "average_order_value": None, "customers": 0})


def _summary(session: Session, access: CompanyAccess, dimension: Dimension, date_from: date,
             date_to: date, place: Place) -> OriginSummary:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
    is_sale = SalesLine.line_type == LineType.SALE
    is_unit = SalesLine.line_type.in_(UNIT_TYPES)
    group = text_key(dimension.column)
    rows = session.execute(lines.with_only_columns(
        SalesLine.currency, group.label("text"),
        func.sum(SalesLine.amount).label("net"),
        func.count(SalesLine.document_id.distinct()).filter(is_sale).label("orders"),
        func.count().filter(is_sale, SalesLine.document_id.is_(None)).label("without_doc"),
        func.coalesce(func.sum(SalesLine.quantity).filter(is_unit), 0).label("units"),
        func.count().filter(is_unit, SalesLine.quantity.is_(None)).label("without_quantity"),
        func.count(SalesLine.customer_ref.distinct()).filter(is_sale).label("customers"),
        *margins.line_columns())
        .group_by(SalesLine.currency, group)).all()
    with_margin = margins.has_costs(session, access)
    names = _names(session, lines, dimension)

    by_currency: dict[str, list] = {}
    for row in rows:
        by_currency.setdefault(row.currency, []).append(row)
    result = []
    for currency in sorted(by_currency):
        found = by_currency[currency]
        total = sum((r.net for r in found), Decimal("0"))
        items = []
        for r in found:
            orders = None if r.without_doc else r.orders
            items.append(OriginSales(
                key=group_key(r.text), name=names.get(r.text), net_sales=r.net,
                share_pct=share(r.net, total), orders=orders,
                units=None if r.without_quantity else r.units,
                # Como el importe medio del panel (indicators._block).
                average_order_value=(r.net / orders).quantize(Decimal("0.01")) if orders else None,
                customers=r.customers,
                margin=margins.margin_of(r.net, r.costed_net, r.cost, r.costed_lines)
                if with_margin else None))
        items.sort(key=lambda i: (-i.net_sales, i.name is None, i.key))
        result.append(CurrencyOrigins(currency, total, items,
                                      margins.total(total, found) if with_margin else None))
    return OriginSummary(tz.key, date_from, date_to, dimension, result)


def values(session: Session, *, access: CompanyAccess) -> list[DimensionValues]:
    """Las dimensiones con datos en la empresa y sus valores, por nombre, para elegir el filtro.

    Lo que lee cada carga lo dice la copia de su perfil: una dimensión que no lee ninguna no
    tiene datos, y en ese caso no se mira ni una línea."""
    access.require(Permission.VIEW)
    read = {batch_id: (profile.get("columns") or {}) for batch_id, profile in session.execute(
        select(ImportBatch.id, ImportBatch.profile_snapshot)
        .where(ImportBatch.company_id == access.company_id,
               ImportBatch.status == BatchStatus.CONFIRMED))}
    result = []
    for dimension in Dimension:
        batches = [batch_id for batch_id, columns in read.items() if dimension.value in columns]
        if not batches:
            continue
        lines = counted_sales_lines(access).where(SalesLine.import_batch_id.in_(batches),
                                                  SalesLine.line_type.in_(NET_SALES_TYPES))
        found = [OriginValue(group_key(text), name)
                 for text, name in _names(session, lines, dimension).items()]
        if not found:
            continue
        found.sort(key=lambda value: value.key)
        some_without = len(batches) < len(read) or session.scalar(
            select(lines.where(dimension.column.is_(None)).exists()))
        result.append(DimensionValues(
            dimension, [*found, OriginValue(NO_TEXT, None)] if some_without else found))
    return result


def _names(session: Session, lines, dimension: Dimension) -> dict[str, str]:
    """Texto agrupado -> su forma más frecuente en esas líneas."""
    text = text_key(dimension.column)
    return most_frequent_forms(session.execute(
        lines.where(dimension.column.is_not(None))
        .with_only_columns(text, dimension.column, func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(text, dimension.column)))
