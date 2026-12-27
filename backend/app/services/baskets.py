"""Productos que se compran juntos (IMPROVEMENTS.md, mejora 10; D84).

Un pedido es un número de documento con alguna venta; de cada uno cuenta qué productos
lleva, no cuántas líneas ni cuántas unidades. De un producto se dan los que coinciden con
él en 20 pedidos o más, ordenados por *lift*: cuántas veces más se dan juntos de lo que
saldría si no tuvieran nada que ver. Que vayan juntos no dice que uno haga comprar el otro.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, share
from app.services.imports.canonical import LineType
from app.services.places import EVERYWHERE, Place
from app.services.products import ranked_names

MIN_ORDERS_TOGETHER = 20
MAX_ITEMS = 10

DEFINITIONS = texts({
    "orders": "Solo cuentan las ventas con número de pedido; no las anulaciones ni las "
              "devoluciones. Salen los productos que coinciden en {min_orders} pedidos "
              "o más (D84).",
    "confidence": "De cada 100 pedidos con el producto elegido, cuántos llevan también el otro.",
    "lift": "Cuántas veces más van juntos de lo que saldría si no tuvieran nada que ver: 1 es lo "
            "esperable. Que vayan juntos no quiere decir que uno haga comprar el otro.",
}, min_orders=MIN_ORDERS_TOGETHER)


@dataclass(frozen=True, slots=True)
class Companion:
    product_ref: str
    product_name: str | None
    orders_together: int
    confidence_pct: Decimal         # Sobre los pedidos del producto elegido.
    lift: Decimal


@dataclass(frozen=True, slots=True)
class Together:
    currency: str
    product_ref: str
    orders: int                     # Pedidos con algún producto.
    product_orders: int             # Los que llevan el elegido.
    lines_without_order: int        # Líneas de venta de productos sin número de pedido.
    min_orders: int
    items: list[Companion]


def together(session: Session, *, access: CompanyAccess, currency: str, product_ref: str,
             date_from: date, date_to: date, place: Place = EVERYWHERE) -> Together:
    """Los productos que van en los mismos pedidos que `product_ref`, de más a menos *lift*, si es
    mayor que 1."""
    _, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type == LineType.SALE,
                        SalesLine.product_ref.is_not(None))
    without_order = session.scalar(lines.where(SalesLine.document_id.is_(None))
                                   .with_only_columns(func.count()))

    # Cada producto una vez por pedido. Se recorre una sola vez y se usa en todo.
    pairs = (lines.where(SalesLine.document_id.is_not(None))
             .with_only_columns(SalesLine.document_id.label("doc"),
                                SalesLine.product_ref.label("ref"))
             .distinct().cte("pairs").prefix_with("MATERIALIZED"))
    mine = select(pairs.c.doc).where(pairs.c.ref == product_ref).cte("mine")
    shared = (select(pairs.c.ref, func.count().label("together"))
              .join(mine, mine.c.doc == pairs.c.doc).where(pairs.c.ref != product_ref)
              .group_by(pairs.c.ref).having(func.count() >= MIN_ORDERS_TOGETHER).cte("shared"))
    found = (select(shared.c.ref, shared.c.together, func.count().label("own"))
             .join(pairs, pairs.c.ref == shared.c.ref)
             .group_by(shared.c.ref, shared.c.together).subquery("found"))
    counts = select(
        select(func.count(pairs.c.doc.distinct())).scalar_subquery().label("orders"),
        select(func.count()).select_from(mine).scalar_subquery().label("product_orders")
    ).subquery("counts")
    # Con `orders` y `product_orders` fijos, ordenar por lift es ordenar por together / own.
    rows = session.execute(
        select(counts, found)
        # Solo las que van juntas más de lo esperable: lift > 1, sin dividir.
        .outerjoin(found, found.c.together * counts.c.orders > counts.c.product_orders * found.c.own)
        .order_by((found.c.together * Decimal(1) / found.c.own).desc(),
                  found.c.together.desc(), found.c.ref)
        .limit(MAX_ITEMS)).all()
    orders, product_orders = rows[0].orders, rows[0].product_orders
    companions = [row for row in rows if row.ref is not None]

    names = {}
    if companions:
        ranked = ranked_names(lines.where(SalesLine.product_ref.in_([r.ref for r in companions])))
        names = dict(session.execute(select(ranked.c.ref, ranked.c.name)
                                     .where(ranked.c.position == 1)).all())
    return Together(
        currency, product_ref, orders, product_orders, without_order, MIN_ORDERS_TOGETHER,
        [Companion(r.ref, names.get(r.ref), r.together,
                   share(Decimal(r.together), Decimal(product_orders)),
                   (Decimal(r.together) * orders / (Decimal(product_orders) * r.own))
                   .quantize(Decimal("0.01"), ROUND_HALF_UP))
         for r in companions])
