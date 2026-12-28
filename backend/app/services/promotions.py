"""Qué cupón o promoción fue, cuánto costó y qué dejó (D123).

- Una promoción es el motivo que trae cada línea (`discount_reason`), agrupado como los demás
  textos (D55). Los descuentos sin motivo van aparte, con la clave «none».
- Se ha usado en un pedido si una venta o un descuento suyo lo lleva. Lo que dejó son las ventas
  netas del pedido entero: con dos promociones cuenta en las dos, y las filas no se suman.
- Los descuentos en su propia línea y los restados en el precio van por separado (D78).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import and_, case, false, func, literal, or_, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services import margins
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, most_frequent_forms
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.places import EVERYWHERE, Place, group_key, text_key

_ZERO = Decimal("0")

DEFINITIONS = texts({
    "promotion": "El cupón o la promoción que dice cada línea del archivo, sin distinguir mayúsculas "
                 "ni espacios sobrantes; se muestra la forma más frecuente. Varios códigos juntos en "
                 "la misma celda cuentan como una promoción propia. Los descuentos sin ese dato van "
                 "en «Sin motivo».",
    "orders": "Pedidos distintos en los que se usó, aunque no descontara nada. Sin dato si alguna de "
              "sus líneas no tiene número de pedido.",
    "discounts": "Descuentos que vienen en su propia línea, como un vale.",
    "price_discounts": "Descuentos que las ventas ya llevan restados en el precio. Van como vienen en "
                       "el archivo, con impuestos si sus precios los incluyen. No se suman a los otros.",
    "net_sales": "Ventas netas de los pedidos enteros en los que se usó, con lo que se devolvió con "
                 "el mismo número de pedido en el periodo. Un pedido con dos promociones cuenta en "
                 "las dos: las filas no se pueden sumar. No dice cuánto se habría vendido sin ella.",
    "average_order_value": "Esas ventas netas entre los pedidos.",
})


@dataclass(frozen=True, slots=True)
class PromotionSales:
    key: str
    name: str | None                    # La forma más frecuente; None, sin motivo.
    orders: int | None
    discounts: Decimal                  # En positivo.
    price_discounts: Decimal | None     # None si ninguna de sus ventas trae ese dato.
    net_sales: Decimal
    average_order_value: Decimal | None
    margin: margins.Margin | None = None


@dataclass(frozen=True, slots=True)
class CurrencyPromotions:
    currency: str
    promoted_orders: int                # Pedidos con alguna promoción, contados una vez.
    promoted_net_sales: Decimal
    promotions: list[PromotionSales]


@dataclass(frozen=True, slots=True)
class PromotionSummary:
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyPromotions]


_WHOLE = ("net", "costed_net", "cost", "costed_lines")     # Lo que se suma del pedido entero.


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE) -> PromotionSummary:
    """Las promociones del periodo, por moneda, de más a menos ventas netas de sus pedidos."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
    reason = text_key(SalesLine.discount_reason)
    is_sale = SalesLine.line_type == LineType.SALE
    is_discount = SalesLine.line_type == LineType.DISCOUNT
    is_marked = or_(and_(is_sale, or_(SalesLine.discount_reason.is_not(None), SalesLine.discount_amount > 0)),
                    is_discount)
    # `discount_amount` puede faltar: sin el coalesce, esas líneas quedarían en un tercer grupo.
    in_promotion = func.coalesce(is_marked, false())
    marked = lines.where(is_marked)

    # Una fila por pedido y promoción, y otra con el resto del pedido. Sus totales se suman después
    # con una ventana: uniendo las líneas con sus pedidos, PostgreSQL tardaba 12 s con 541.909.
    parts = lines.with_only_columns(
        SalesLine.currency, SalesLine.document_id, in_promotion.label("promoted"),
        case((in_promotion, reason)).label("reason"),
        func.coalesce(-func.sum(SalesLine.amount).filter(is_discount), literal(_ZERO)).label("own"),
        func.sum(SalesLine.discount_amount).filter(is_sale).label("price"),
        *_net_columns()).group_by("currency", "document_id", "promoted", "reason").subquery()

    def whole(name: str):
        """Lo del pedido entero; sin número de pedido, solo lo de sus líneas."""
        order = func.sum(parts.c[name]).over(partition_by=(parts.c.currency, parts.c.document_id))
        return case((parts.c.document_id.is_(None), parts.c[name]), else_=order).label(name)

    orders = select(parts.c.currency, parts.c.document_id, parts.c.promoted, parts.c.reason, parts.c.own,
                    parts.c.price, *(whole(name) for name in _WHOLE)).subquery()
    rows = session.execute(
        select(orders.c.currency, orders.c.reason,
               func.count(orders.c.document_id).label("orders"),
               func.count().filter(orders.c.document_id.is_(None)).label("without_order"),
               func.sum(orders.c.own).label("own"), func.sum(orders.c.price).label("price"),
               *(func.sum(orders.c[name]).label(name) for name in _WHOLE))
        .where(orders.c.promoted).group_by(orders.c.currency, orders.c.reason)).all()
    once = select(orders.c.currency, orders.c.document_id, orders.c.net).where(
        orders.c.promoted, orders.c.reason.is_not(None), orders.c.document_id.is_not(None)).distinct().subquery()
    promoted = {currency: (count, net) for currency, count, net in session.execute(
        select(once.c.currency, func.count(), func.sum(once.c.net)).group_by(once.c.currency))}
    names = most_frequent_forms(session.execute(
        marked.where(SalesLine.discount_reason.is_not(None))
        .with_only_columns(reason, SalesLine.discount_reason, func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(reason, SalesLine.discount_reason)).all())
    with_margin = margins.has_costs(session, access)

    by_currency: dict[str, list[PromotionSales]] = {}
    for row in rows:
        used = None if row.without_order else row.orders
        by_currency.setdefault(row.currency, []).append(PromotionSales(
            key=group_key(row.reason), name=names.get(row.reason), orders=used,
            discounts=row.own, price_discounts=row.price, net_sales=row.net,
            average_order_value=(row.net / used).quantize(Decimal("0.01")) if used else None,
            margin=margins.margin_of(row.net, row.costed_net, row.cost, row.costed_lines)
            if with_margin else None))
    return PromotionSummary(tz.key, date_from, date_to, [
        CurrencyPromotions(currency, *promoted.get(currency, (0, _ZERO)), sorted(
            by_currency[currency], key=lambda p: (p.name is None, -p.net_sales, p.key)))
        for currency in sorted(by_currency)])


def _net_columns() -> tuple:
    """Ventas netas y lo que hace falta para su margen."""
    return (func.sum(SalesLine.amount).label("net"), *margins.line_columns())
