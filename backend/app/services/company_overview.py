"""Resumen de las empresas de una persona (mejora 19, D110).

Cada una se consulta con su propio acceso y dentro de su contexto de PostgreSQL (seguridad a
nivel de fila), como cualquier petición suya. No hay ningún total entre empresas.

Las cifras son las del panel (totales precalculados) del último mes completo de cada una.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import _
from app.db.tenancy import enter_company, leave_company
from app.models import BatchStatus, ImportBatch, Role
from app.services import alerts, companies, indicators
from app.services.access import require_access
from app.services.indicators import Indicator


@dataclass(frozen=True, slots=True)
class CurrencyMonth:
    currency: str
    net_sales: Decimal
    change: Indicator               # Frente al mes anterior (D26).
    orders: Indicator


@dataclass(frozen=True, slots=True)
class Overview:
    id: uuid.UUID
    name: str
    role: Role
    is_example: bool
    month: date | None              # El último completo; su primer día.
    last_day: date | None           # Último día con ventas.
    last_load_at: datetime | None
    unread_alerts: int
    by_currency: list[CurrencyMonth]
    comparison_unavailable_reason: str | None


def of_user(session: Session, *, user_id: uuid.UUID) -> list[Overview]:
    """Todas las empresas de las que es miembro, por nombre."""
    result = []
    for company in companies.list_user_companies(session, user_id=user_id):
        access = require_access(session, user_id=user_id, company_id=company.id)
        enter_company(session, company.id)
        try:
            result.append(_of_company(session, access, company))
        finally:
            leave_company(session)
    return result


def _of_company(session: Session, access, company: companies.UserCompany) -> Overview:
    covered = indicators.coverage(session, access=access)
    last_load = session.scalar(select(func.max(ImportBatch.confirmed_at)).where(
        ImportBatch.company_id == access.company_id, ImportBatch.status == BatchStatus.CONFIRMED))
    unread = alerts.unread_counts(session, user_id=access.user_id,
                                  company_ids=[access.company_id]).get(access.company_id, 0)
    month = (alerts.last_complete_month(covered.first_day, covered.last_day)
             if covered.first_day else None)
    blocks, reason = [], None
    if month is not None:
        before = month - timedelta(days=1)
        end = (month + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        summary = indicators.summary(
            session, access=access, date_from=month, date_to=end,
            compare=indicators.Comparison.CUSTOM, compare_from=before.replace(day=1),
            compare_to=before)
        reason = summary.comparison_unavailable_reason
        changes = {block.currency: block.net_sales for block in summary.changes or []}
        missing = Indicator.unavailable(reason or _("no hay con qué comparar"))
        blocks = [CurrencyMonth(block.currency, block.net_sales.value,
                                changes.get(block.currency, missing), block.orders)
                  for block in summary.current.by_currency]
    return Overview(company.id, company.name, company.role, company.is_example, month,
                    covered.last_day, last_load, unread, blocks, reason)
