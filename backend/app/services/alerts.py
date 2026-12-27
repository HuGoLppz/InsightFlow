"""Avisos dentro de la aplicación (mejora 6, D111).

Umbrales fijos, cada moneda aparte y solo meses completos (empezados con datos y con ventas
hasta su último día), con 3 como mínimo:

- `sales_drop`: las ventas netas del último mes completo están un 20 % o más por debajo de las
  del anterior.
- `returns_up`: sus devoluciones son el doble o más de lo habitual, la media de los 6 meses
  completos anteriores (con 3 como mínimo).
- `no_data`: han pasado 35 días o más desde el último día con ventas.

El trabajador los mira cuando cambian las cargas confirmadas de una empresa y una vez al día.
Un aviso es de un mes y una moneda (o de un último día): la misma situación no avisa dos veces.
Si deja de darse, se retira. Solo una carga nueva avisa de un mes: revertir no.

El trabajador usa el rol propietario: aquí el filtro por empresa lo pone el código.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Text, cast, func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import (Alert, AlertCheck, AlertRead, BatchStatus, Company, ImportBatch, SalesBucket,
                        SalesLine)
from app.services.access import CompanyAccess, Permission
from app.services.imports.canonical import LineType

logger = logging.getLogger("insightflow.alerts")

SALES_DROP_AT = Decimal("0.8")      # Ventas del mes, como mucho, frente a las del anterior.
RETURNS_TIMES = 2
USUAL_MONTHS = 6
MIN_MONTHS = 3
NO_DATA_DAYS = 35
MAX_LISTED = 100

_Key = tuple[str, str, date]        # Tipo, moneda y periodo.


class Listed(NamedTuple):
    id: uuid.UUID
    kind: str
    currency: str
    period: date
    created_at: datetime
    read: bool
    data: dict


# --- Lo que ve cada persona --------------------------------------------------------------

def list_alerts(session: Session, *, access: CompanyAccess, today: date | None = None) -> list[Listed]:
    """Los avisos en pie, lo más reciente primero. Cualquier miembro."""
    access.require(Permission.VIEW)
    read = (select(AlertRead.alert_id).where(AlertRead.alert_id == Alert.id,
                                             AlertRead.user_id == access.user_id).exists())
    rows = session.execute(
        select(Alert.id, Alert.kind, Alert.currency, Alert.period, Alert.created_at, read, Alert.data)
        .where(Alert.company_id == access.company_id, Alert.retired_at.is_(None))
        .order_by(Alert.created_at.desc(), Alert.period.desc(), Alert.kind, Alert.currency)
        .limit(MAX_LISTED))
    today = today or datetime.now(_timezone(session, access.company_id)).date()
    items = [Listed(*row) for row in rows]
    return [item._replace(data={"days": (today - item.period).days}) if item.kind == "no_data" else item
            for item in items]


def mark_read(session: Session, *, access: CompanyAccess, ids: list[uuid.UUID]) -> None:
    """Quien lo pide ha visto esos avisos. Los que no son de la empresa se ignoran."""
    access.require(Permission.VIEW)
    own = session.scalars(select(Alert.id).where(Alert.company_id == access.company_id,
                                                 Alert.id.in_(ids))).all()
    if own:
        session.execute(insert(AlertRead).on_conflict_do_nothing(), [
            {"alert_id": alert_id, "user_id": access.user_id, "company_id": access.company_id}
            for alert_id in own])
        session.commit()


def unread_counts(session: Session, *, user_id: uuid.UUID,
                  company_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Cuántos avisos en pie le quedan por leer en cada una de esas empresas, que son suyas."""
    read = select(AlertRead.alert_id).where(AlertRead.alert_id == Alert.id,
                                            AlertRead.user_id == user_id).exists()
    return dict(session.execute(
        select(Alert.company_id, func.count())
        .where(Alert.company_id.in_(company_ids), Alert.retired_at.is_(None), ~read)
        .group_by(Alert.company_id)).all())


# --- El trabajador -----------------------------------------------------------------------

def run_due(session: Session, *, now: datetime) -> int:
    """Mira las empresas cuyas cargas han cambiado o que hoy no se han mirado. Devuelve cuántas.
    Hace commit por empresa."""
    batches = (select(func.string_agg(cast(ImportBatch.id, Text),
                                      aggregate_order_by(",", ImportBatch.id)))
               .where(ImportBatch.company_id == Company.id, ImportBatch.status == BatchStatus.CONFIRMED)
               .scalar_subquery())
    rows = session.execute(
        select(Company.id, Company.timezone, Company.is_example, func.coalesce(batches, ""),
               AlertCheck.batches, AlertCheck.checked_on)
        .outerjoin(AlertCheck, AlertCheck.company_id == Company.id)
        .where(Company.delete_after.is_(None))).all()
    done = 0
    for company_id, zone, example, current, before, checked_on in rows:
        today = now.astimezone(ZoneInfo(zone)).date()
        if before == current and checked_on is not None and checked_on >= today:
            continue
        try:
            new_data = bool(set(current.split(",")) - set((before or "").split(",")) - {""})
            sync(session, company_id, ZoneInfo(zone), today=today, now=now, new_data=new_data,
                 example=example)
            values = {"batches": current, "checked_on": today}
            session.execute(insert(AlertCheck).values(company_id=company_id, **values)
                            .on_conflict_do_update(index_elements=["company_id"], set_=values))
            session.commit()
            done += 1
        except (SQLAlchemyError, ValueError) as exc:
            # Una empresa no deja sin avisos a las demás. Sin parámetros: llevan datos.
            session.rollback()
            logger.warning("Empresa %s: no se han podido mirar sus avisos: %s", company_id,
                           type(exc).__name__, extra={"company_id": company_id})
    return done


def sync(session: Session, company_id: uuid.UUID, tz: ZoneInfo, *, today: date, now: datetime,
         new_data: bool, example: bool = False) -> None:
    """Deja los avisos de una empresa como piden sus datos de ahora. Sin commit."""
    existing = {(a.kind, a.currency, a.period): a for a in session.scalars(
        select(Alert).where(Alert.company_id == company_id))}
    first, last = _data_days(session, company_id, tz)
    latest = None
    holding: dict[_Key, dict] = {}
    if first is not None:
        latest = last_complete_month(first, last)
        months = {period for kind, _, period in existing if kind != "no_data"} | {latest}
        for month in months:
            holding.update(_of_month(session, company_id, tz, month, first, last))
        # La empresa de ejemplo tiene sus ventas inventadas hasta el día en que se creó (D92).
        if (today - last).days >= NO_DATA_DAYS and not example:
            holding["no_data", "", last] = {}

    for key, alert in existing.items():
        if key in holding:
            alert.data, alert.retired_at = holding[key], None
        elif alert.retired_at is None:
            alert.retired_at = now
    new = [{"company_id": company_id, "kind": kind, "currency": currency, "period": period, "data": data}
           for (kind, currency, period), data in holding.items()
           if (kind, currency, period) not in existing
           and (kind == "no_data" or (new_data and period == latest))]
    if new:
        session.execute(insert(Alert).on_conflict_do_nothing(), new)


# --- Las reglas --------------------------------------------------------------------------

def _of_month(session: Session, company_id: uuid.UUID, tz: ZoneInfo, month: date | None,
              first: date, last: date) -> dict[_Key, dict]:
    """Las situaciones que se dan en un mes. Ninguna si no está completo o no hay 3."""
    if month is None:
        return {}
    complete = [m for m in _months_before(month, USUAL_MONTHS + 1) if first <= m and _month_end(m) <= last]
    # Los meses anteriores a la ventana también cuentan para saber si hay tres.
    if month not in complete or len(complete) < MIN_MONTHS:
        return {}
    start, end = complete[0], _month_end(month)
    sales = _net_sales(session, company_id, tz, start, end)
    returns = _returns(session, company_id, tz, start, end)
    previous = _months_before(month, 2)[0]
    found: dict[_Key, dict] = {}
    for currency in {c for c, _ in sales}:
        now_sold = sales.get((currency, month), Decimal(0))
        before = sales.get((currency, previous), Decimal(0))
        if before > 0 and now_sold <= before * SALES_DROP_AT:
            change = ((now_sold - before) * 100 / before).quantize(Decimal("0.1"), ROUND_HALF_UP)
            found["sales_drop", currency, month] = {
                "value": _money(now_sold), "reference": _money(before), "change_pct": str(change)}
        since = min(m for c, m in sales if c == currency)
        usual = [m for m in complete if since <= m < month][-USUAL_MONTHS:]
        total = sum((returns.get((currency, m), Decimal(0)) for m in usual), Decimal(0))
        back = returns.get((currency, month), Decimal(0))
        if len(usual) >= MIN_MONTHS and total > 0 and back * len(usual) >= RETURNS_TIMES * total:
            found["returns_up", currency, month] = {
                "value": _money(back), "reference": _money(total / len(usual)), "months": len(usual)}
    return found


def _data_days(session: Session, company_id: uuid.UUID, tz: ZoneInfo) -> tuple[date | None, date | None]:
    first, last = session.execute(
        _confirmed(SalesBucket, company_id).where(SalesBucket.net_line_count > 0)
        .with_only_columns(func.min(SalesBucket.bucket_start), func.max(SalesBucket.bucket_start))).one()
    if first is None:
        return None, None
    return first.astimezone(tz).date(), last.astimezone(tz).date()


def _net_sales(session: Session, company_id: uuid.UUID, tz: ZoneInfo, start: date, end: date) -> dict:
    return _by_month(session, _confirmed(SalesBucket, company_id).where(SalesBucket.net_line_count > 0),
                     SalesBucket.currency, SalesBucket.bucket_start,
                     func.sum(SalesBucket.net_amount), tz, start, end)


def _returns(session: Session, company_id: uuid.UUID, tz: ZoneInfo, start: date, end: date) -> dict:
    """Lo devuelto, en positivo. Las anulaciones son otra cosa (D78)."""
    return _by_month(session, _confirmed(SalesLine, company_id).where(SalesLine.line_type == LineType.RETURN),
                     SalesLine.currency, SalesLine.transaction_date, -func.sum(SalesLine.amount),
                     tz, start, end)


def _by_month(session: Session, query, currency, moment, total, tz: ZoneInfo, start: date,
              end: date) -> dict:
    month = cast(func.date_trunc("month", func.timezone(tz.key, moment)), Date)
    after = end + timedelta(days=1)
    rows = session.execute(
        query.where(moment >= datetime(start.year, start.month, start.day, tzinfo=tz),
                    moment < datetime(after.year, after.month, after.day, tzinfo=tz))
        .with_only_columns(currency, month, total).group_by(currency, month))
    return {(code, first): amount for code, first, amount in rows}


def _confirmed(table, company_id: uuid.UUID):
    return (select(table)
            .join(ImportBatch, (ImportBatch.id == table.import_batch_id)
                  & (ImportBatch.company_id == table.company_id))
            .where(table.company_id == company_id, ImportBatch.status == BatchStatus.CONFIRMED))


def last_complete_month(first: date, last: date) -> date | None:
    """El primer día del último mes empezado con datos y con ventas hasta su último día."""
    month = last.replace(day=1)
    if _month_end(month) > last:
        month = (month - timedelta(days=1)).replace(day=1)
    return month if month >= first else None


def _months_before(month: date, count: int) -> list[date]:
    """Los `count` meses que acaban en `month`, del más antiguo a él."""
    index = month.year * 12 + month.month - 1
    return [date(i // 12, i % 12 + 1, 1) for i in range(index - count + 1, index + 1)]


def _month_end(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), ROUND_HALF_UP))


def _timezone(session: Session, company_id: uuid.UUID) -> ZoneInfo:
    return ZoneInfo(session.get(Company, company_id).timezone)
