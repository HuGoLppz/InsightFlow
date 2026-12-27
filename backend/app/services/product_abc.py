"""Productos que sostienen el negocio: grupos A, B y C (D82).

En una moneda y un periodo, los productos van de más a menos ventas netas (D34; los
empates, por código) y se suman uno tras otro. Grupo A, hasta el 80 % de las ventas;
B, hasta el 95 %; C, el resto. El producto que cruza un corte entra en el grupo de
arriba. Los de ventas netas 0 o negativas no entran en el reparto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Select, case, func, literal_column, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, share
from app.services.indicators import UNIT_TYPES
from app.services.places import EVERYWHERE, Place

CUT_A, CUT_B = 80, 95

DEFINITIONS = texts({
    "groups": "Los productos, de más a menos ventas netas (D34) y sumando: grupo A, los que hacen "
              "el {cut_a} % de las ventas; B, los siguientes hasta el {cut_b} %; C, el resto. El "
              "producto que cruza un corte entra en el grupo de arriba.",
    "share": "Parte de los productos: sobre todos los del periodo. Parte de las ventas: sobre las "
             "de los productos que entran en el reparto.",
    "excluded": "Los productos con ventas netas de 0 o negativas no entran en ningún grupo.",
}, cut_a=CUT_A, cut_b=CUT_B)


class AbcGroup(StrEnum):
    A = "a"
    B = "b"
    C = "c"


@dataclass(frozen=True, slots=True)
class GroupShare:
    group: AbcGroup
    products: int
    products_pct: Decimal       # Sobre todos los productos del periodo.
    net_sales: Decimal
    share_pct: Decimal          # Sobre las ventas de los que entran en el reparto.


@dataclass(frozen=True, slots=True)
class Groups:
    currency: str
    products: int               # Todos los del periodo, entren o no.
    groups: list[GroupShare]    # A, B y C; vacío si ninguno tiene ventas netas positivas.
    excluded_products: int
    excluded_net_sales: Decimal


def grouped(lines: Select):
    """(ref, net, abc) de los productos de esas líneas que entran en el reparto. `lines` ya son
    las de productos con código, de una sola moneda."""
    totals = (lines.with_only_columns(SalesLine.product_ref.label("ref"),
                                      func.sum(SalesLine.amount).label("net"))
              .group_by(SalesLine.product_ref).subquery("abc_totals"))
    # `before`: lo que suman los productos que van por delante. Decide el grupo.
    running = func.sum(totals.c.net).over(order_by=(totals.c.net.desc(), totals.c.ref))
    ranked = (select(totals.c.ref, totals.c.net, (running - totals.c.net).label("before"),
                     func.sum(totals.c.net).over().label("total"))
              .where(totals.c.net > 0).subquery("abc_ranked"))
    group = case((ranked.c.before * 100 < ranked.c.total * CUT_A, literal_column("'a'")),
                 (ranked.c.before * 100 < ranked.c.total * CUT_B, literal_column("'b'")),
                 else_=literal_column("'c'"))
    return select(ranked.c.ref, ranked.c.net, group.label("abc")).subquery("abc")


def summary(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
            date_to: date, place: Place = EVERYWHERE) -> Groups:
    """Cuántos productos y qué parte de las ventas tiene cada grupo."""
    _, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(UNIT_TYPES),
                        SalesLine.product_ref.is_not(None))
    groups = grouped(lines)
    found = {row.abc: row for row in session.execute(
        select(groups.c.abc, func.count().label("products"), func.sum(groups.c.net).label("net"))
        .group_by(groups.c.abc))}
    products, net = session.execute(lines.with_only_columns(
        func.count(SalesLine.product_ref.distinct()), func.sum(SalesLine.amount))).one()
    total = sum((row.net for row in found.values()), Decimal(0))
    result = []
    for group in AbcGroup if found else ():
        row = found.get(group.value)
        count, amount = (row.products, row.net) if row else (0, Decimal(0))
        result.append(GroupShare(group, count, share(Decimal(count), Decimal(products)), amount,
                                 share(amount, total)))
    return Groups(currency, products, result,
                  products - sum(g.products for g in result), (net or Decimal(0)) - total)
