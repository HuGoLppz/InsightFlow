"""Retención por cohortes: de los clientes que compraron por primera vez en un mes, cuántos
vuelven a comprar en cada uno de los meses siguientes (IMPROVEMENTS.md, mejora 8; D77).

- El grupo (cohorte) de un cliente es el mes de su primera venta en la moneda, en toda la
  historia confirmada: el mismo «nuevo» de D37, así que los tamaños coinciden.
- Vuelve en un mes quien tiene en él alguna venta, compre o no en los meses de en medio.
- Un grupo de menos de 10 clientes no lleva porcentajes: uno solo los movería demasiado.
- El mes del último día con ventas de la empresa puede no haber terminado: se marca.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, local_period_start, share
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity, period_starts
from app.services.new_customers import SHORT_HISTORY_DAYS, history_from
from app.services.places import EVERYWHERE, Place

MIN_CUSTOMERS = 10
# Lo que se enseña: los 24 últimos grupos y los 12 meses siguientes a cada uno.
MAX_COHORTS = 24
MAX_MONTHS = 12

DEFINITIONS = texts({
    "cohort": "Cada fila reúne a los clientes identificados cuya primera compra en esta moneda, "
              "en toda la historia confirmada, es de ese mes (D77).",
    "retention": "Qué porcentaje de ellos hizo alguna compra 1, 2, 3… meses después. Se mira cada "
                 "mes por separado: un cliente puede faltar uno y volver al siguiente. Las "
                 "devoluciones no son compras.",
    "small": "Los grupos de menos de {min_customers} clientes no llevan porcentajes: un solo "
             "cliente los cambiaría demasiado.",
    "history": "Nadie sabe qué compró un cliente antes del primer día con datos: en los grupos que "
               "empiezan con menos de {history_days} días de historia, muchos ya eran "
               "clientes.",
}, min_customers=MIN_CUSTOMERS, history_days=SHORT_HISTORY_DAYS)


@dataclass(frozen=True, slots=True)
class CohortMonth:
    customers: int                  # Los del grupo con alguna venta en ese mes.
    share_pct: Decimal | None       # Del tamaño del grupo; None si el grupo es pequeño.
    complete: bool                  # False si los datos acaban antes que el mes.


@dataclass(frozen=True, slots=True)
class Cohort:
    month: date
    customers: int
    complete: bool
    short_history: bool
    months: list[CohortMonth]       # El primero, el mes siguiente al de la primera compra.


@dataclass(frozen=True, slots=True)
class Retention:
    last_day: date | None           # Hasta dónde hay datos; None si no hay ventas.
    history_from: date | None       # Primer día con ventas confirmadas en la moneda.
    cohorts: list[Cohort]


def retention(session: Session, *, access: CompanyAccess, currency: str,
              place: Place = EVERYWHERE) -> Retention:
    """Los grupos por mes de primera compra, del más antiguo al más reciente."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return Retention(None, None, [])
    last_day = covered.last_day
    tz, lines = lines_in_period(session, access, covered.first_day, last_day, place)
    month = local_period_start(Granularity.MONTH, tz).label("month")
    ref = SalesLine.customer_ref
    active = (lines.where(SalesLine.currency == currency, SalesLine.line_type == LineType.SALE,
                          ref.is_not(None))
              .with_only_columns(ref.label("ref"), month).distinct().subquery())
    grouped = select(active.c.month, func.min(active.c.month).over(
        partition_by=active.c.ref).label("cohort")).subquery()
    counts = {(cohort, at): n for cohort, at, n in session.execute(
        select(grouped.c.cohort, grouped.c.month, func.count())
        .group_by(grouped.c.cohort, grouped.c.month))}
    if not counts:
        return Retention(last_day, None, [])

    since = history_from(session, access, tz, [currency])[currency]
    starts = period_starts(min(cohort for cohort, _ in counts), last_day, Granularity.MONTH)
    # Solo el último mes puede estar sin terminar.
    open_month = None if (last_day + timedelta(days=1)).day == 1 else last_day.replace(day=1)

    def build(position: int, start: date) -> Cohort:
        size = counts.get((start, start), 0)
        following = starts[position + 1:position + 1 + MAX_MONTHS]
        actives = [(at, counts.get((start, at), 0)) for at in following]
        return Cohort(
            month=start, customers=size, complete=start != open_month,
            short_history=(start - since).days < SHORT_HISTORY_DAYS,
            months=[CohortMonth(n, share(Decimal(n), Decimal(size)) if size >= MIN_CUSTOMERS
                                else None, at != open_month) for at, n in actives])

    cohorts = [build(position, start) for position, start in enumerate(starts)]
    return Retention(last_day, since, cohorts[-MAX_COHORTS:])
