"""Objetivos de ventas netas por mes y moneda, para toda la empresa (mejora 5, D89).

El «mes en curso» es el del último día con ventas, no el de hoy: los datos llegan por
archivos. No hay previsión. Las ventas de un mes son las mismas que enseña el panel
(D1 y D24), sin filtro de lugar.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import BatchStatus, ImportBatch, SalesBucket, SalesTarget
from app.services import activity
from app.services.activity import Action
from app.services import indicators
from app.services.access import CompanyAccess, Permission


@dataclass(frozen=True, slots=True)
class MonthTarget:
    month: int
    currency: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class YearTargets:
    year: int
    currencies: list[str]           # Las de las ventas y las de los objetivos.
    targets: list[MonthTarget]


@dataclass(frozen=True, slots=True)
class Progress:
    currency: str
    target: Decimal
    net_sales: Decimal
    percent: Decimal                # Con un decimal.
    remaining: Decimal              # 0 si ya se ha llegado.
    excess: Decimal                 # Lo que lo pasa; 0 si no.


@dataclass(frozen=True, slots=True)
class MonthProgress:
    month: date | None              # Su primer día; None sin ventas.
    last_day: date | None           # Último día con ventas de la empresa.
    items: list[Progress]           # Solo las monedas con objetivo ese mes.


def month_end(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def of_year(session: Session, *, access: CompanyAccess, year: int | None = None) -> YearTargets:
    """Sin `year`, el del último día con ventas; sin ventas, el de hoy."""
    access.require(Permission.VIEW)
    if year is None:
        year = (indicators.coverage(session, access=access).last_day or date.today()).year
    rows = session.scalars(select(SalesTarget).where(
        SalesTarget.company_id == access.company_id,
        SalesTarget.month >= date(year, 1, 1), SalesTarget.month <= date(year, 12, 1))
        .order_by(SalesTarget.month, SalesTarget.currency)).all()
    sold = session.scalars(
        select(SalesBucket.currency).distinct()
        .join(ImportBatch, (ImportBatch.id == SalesBucket.import_batch_id)
              & (ImportBatch.company_id == SalesBucket.company_id))
        .where(SalesBucket.company_id == access.company_id,
               ImportBatch.status == BatchStatus.CONFIRMED)).all()
    currencies = sorted(set(sold) | {row.currency for row in rows})
    return YearTargets(year, currencies,
                       [MonthTarget(row.month.month, row.currency, row.amount) for row in rows])


def save_year(session: Session, *, access: CompanyAccess, year: int, currency: str,
              amounts: Sequence[Decimal | None]) -> None:
    """Deja los doce meses de ese año y moneda como se dan: sin importe, sin objetivo."""
    access.require(Permission.MANAGE_COMPANY)
    for number, amount in enumerate(amounts, start=1):
        month = date(year, number, 1)
        if amount is None:
            session.execute(delete(SalesTarget).where(
                SalesTarget.company_id == access.company_id, SalesTarget.month == month,
                SalesTarget.currency == currency))
        else:
            session.execute(
                insert(SalesTarget).values(company_id=access.company_id, month=month,
                                           currency=currency, amount=amount)
                .on_conflict_do_update(
                    index_elements=[SalesTarget.company_id, SalesTarget.month, SalesTarget.currency],
                    set_={"amount": amount}))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.TARGETS_UPDATED, detail=f"{year} {currency}")
    session.commit()


def progress(session: Session, *, access: CompanyAccess, month: date | None = None) -> MonthProgress:
    """Cuánto se lleva del objetivo de un mes; sin `month`, del mes en curso."""
    access.require(Permission.VIEW)
    last_day = indicators.coverage(session, access=access).last_day
    month = month or last_day
    if month is None:
        return MonthProgress(None, last_day, [])
    month = month.replace(day=1)
    targets = session.scalars(select(SalesTarget).where(
        SalesTarget.company_id == access.company_id, SalesTarget.month == month)
        .order_by(SalesTarget.currency)).all()
    if not targets:
        return MonthProgress(month, last_day, [])
    sales = {block.currency: block.net_sales.value for block in indicators.summary(
        session, access=access, date_from=month, date_to=month_end(month)).current.by_currency}
    return MonthProgress(month, last_day, [
        _progress(row.currency, row.amount, sales.get(row.currency, Decimal("0")))
        for row in targets])


def _progress(currency: str, target: Decimal, sold: Decimal) -> Progress:
    zero = Decimal("0")
    return Progress(currency, target, sold, (sold / target * 100).quantize(Decimal("0.1")),
                    max(target - sold, zero), max(sold - target, zero))
