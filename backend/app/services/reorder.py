"""Qué pedir y cuánto (D143), con la última foto de existencias y el ritmo de venta.

    venta diaria = unidades netas de los 90 días anteriores a la foto ÷ 90 (o los que haya)
    hay que pedir si  existencias ≤ venta diaria × (plazo del proveedor + margen)
    cuánto            venta diaria × (plazo + margen + días que se quieren cubrir) − existencias

Es una ayuda y no un pedido: no sabe lo que ya está encargado, ni de temporadas, ni de lotes. De
lo agotado avisa de que puede quedarse corta: mientras no hay, no se vende.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import SalesLine, SupplierLeadTime
from app.services import activity, stock
from app.services.access import CompanyAccess, Permission
from app.services.activity import Action
from app.services.places import EVERYWHERE, NO_TEXT, Place, group_key, group_text, text_key
from app.services.sales import counted_sales_lines

LEAD_DAYS = 14          # El plazo de un proveedor del que no se ha dicho.
SAFETY_DAYS = 7
COVER_DAYS = 30
MAX_LEAD_DAYS = 365
_CENT = Decimal("0.01")

DEFINITIONS = texts({
    "when": "Se propone pedir un producto cuando, a su ritmo de venta, lo que queda no llega al plazo "
            "de su proveedor más el margen.",
    "quantity": "Ritmo de venta × (plazo + margen + días que quieres cubrir) − existencias, "
                "redondeado hacia arriba.",
    "rate": "Las unidades netas de los 90 días anteriores a la foto, repartidas por día.",
    "sold_out": "De un producto agotado se ha podido vender menos de lo que se habría vendido: la "
                "cantidad puede quedarse corta.",
    "not_included": "No tiene en cuenta lo que ya has encargado, ni las temporadas, ni los lotes mínimos.",
})


@dataclass(frozen=True, slots=True)
class Suggestion:
    product_ref: str
    product_name: str | None
    supplier_key: str
    supplier: str | None
    quantity: Decimal           # Lo que queda.
    daily_units: Decimal
    days_left: Decimal
    order: int                  # Lo que conviene pedir.
    sold_out: bool
    cost: Decimal | None
    currency: str | None


@dataclass(slots=True)
class Supplier:
    key: str
    name: str | None
    lead_days: int
    own_lead: bool              # Si el plazo lo ha dicho alguien.
    products: int = 0
    units: int = 0
    cost: dict[str, Decimal] = field(default_factory=dict)
    without_cost: int = 0


@dataclass(slots=True)
class Plan:
    snapshot_date: date | None
    days_used: int | None       # None: sin foto o sin bastantes ventas, no se puede calcular.
    safety_days: int
    cover_days: int
    suppliers: list[Supplier]
    items: list[Suggestion]


def plan(session: Session, *, access: CompanyAccess, safety_days: int = SAFETY_DAYS,
         cover_days: int = COVER_DAYS, place: Place = EVERYWHERE) -> Plan:
    """Lo que conviene pedir, lo más urgente primero, y el total de cada proveedor."""
    view = stock.view(session, access=access, place=place)
    result = Plan(view.snapshot.snapshot_date if view.snapshot else None, view.days_used,
                  safety_days, cover_days, [], [])
    suppliers = _suppliers_of_products(session, access)
    leads = dict(session.execute(select(SupplierLeadTime.supplier_key, SupplierLeadTime.days)
                                 .where(SupplierLeadTime.company_id == access.company_id)).all())
    # Todos los proveedores, también sin nada que pedir: para poder decir su plazo.
    found = {key: Supplier(key, name, leads.get(key, LEAD_DAYS), key in leads)
             for key, name in sorted(set(suppliers.values()), key=lambda s: (s[1] or "").lower())}
    for item in view.items if view.days_used else ():
        if item.units_sold is None or item.units_sold <= 0:
            continue
        key, _name = suppliers.get(item.product_ref, (NO_TEXT, None))
        supplier = found.setdefault(key, Supplier(key, None, leads.get(key, LEAD_DAYS), key in leads))
        rate, left = item.units_sold / view.days_used, max(item.quantity, Decimal(0))
        horizon = supplier.lead_days + safety_days
        if left > rate * horizon:
            continue
        order = int((rate * (horizon + cover_days) - left).to_integral_value(ROUND_CEILING))
        if order <= 0:
            continue
        cost = None if item.unit_cost is None else (item.unit_cost * order).quantize(_CENT, ROUND_HALF_UP)
        result.items.append(Suggestion(
            item.product_ref, item.product_name, key, supplier.name, item.quantity,
            rate.quantize(_CENT, ROUND_HALF_UP), (left / rate).quantize(Decimal("0.1"), ROUND_HALF_UP),
            order, left == 0, cost, item.currency if cost is not None else None))
        supplier.products += 1
        supplier.units += order
        if cost is None:
            supplier.without_cost += 1
        else:
            supplier.cost[item.currency] = supplier.cost.get(item.currency, Decimal(0)) + cost
    result.items.sort(key=lambda s: (s.days_left, -s.daily_units, s.product_ref))
    result.suppliers = sorted(found.values(), key=lambda s: (-s.products, s.name is None, (s.name or "").lower()))
    return result


def set_lead_time(session: Session, *, access: CompanyAccess, supplier: str, days: int | None) -> None:
    """Dice cuánto tarda un proveedor; sin días, vuelve al de todos. Hace commit."""
    access.require(Permission.IMPORT)
    name = group_text(supplier, _("el proveedor no es válido: usa una clave de la lista"))
    mine = (SupplierLeadTime.company_id == access.company_id) & (SupplierLeadTime.supplier_key == supplier)
    if days is None:
        session.execute(delete(SupplierLeadTime).where(mine))
    else:
        session.execute(
            insert(SupplierLeadTime).values(company_id=access.company_id, supplier_key=supplier, days=days)
            .on_conflict_do_update(index_elements=["company_id", "supplier_key"], set_={"days": days}))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.LEAD_TIME_SET, target=name or "", detail="" if days is None else str(days))
    session.commit()


def _suppliers_of_products(session: Session, access: CompanyAccess) -> dict[str, tuple[str, str | None]]:
    """El proveedor de cada producto: el de su venta más reciente que lo diga."""
    key = text_key(SalesLine.supplier)
    rows = session.execute(
        counted_sales_lines(access).where(SalesLine.supplier.is_not(None), SalesLine.product_ref.is_not(None))
        .with_only_columns(SalesLine.product_ref, key, SalesLine.supplier)
        .ext(distinct_on(SalesLine.product_ref))
        .order_by(SalesLine.product_ref, SalesLine.transaction_date.desc(), SalesLine.id.desc())).all()
    names: dict[str, str] = {}
    for _ref, text, written in rows:        # Un nombre por proveedor, aunque venga escrito de varias formas.
        names[text] = min(names.get(text, written.strip()), written.strip())
    return {ref: (group_key(text), names[text]) for ref, text, _written in rows}
