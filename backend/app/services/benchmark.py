"""Comparación con otras tiendas (D115).

El trabajador calcula una vez al mes, con el mes anterior ya completo, los cuartiles de cuatro
cifras por sector y moneda, entre las empresas que han aceptado participar. Solo se guarda un
grupo con 10 empresas o más, redondeado y sin ningún identificador de empresa, y un mes
calculado no se rehace. Una petición normal solo lee esa tabla y los datos de su empresa.

Las cifras de cada empresa son las de sus pantallas: el panel (D24 y D74), «Devoluciones»
(D78) y la segunda compra (D100).
"""

from __future__ import annotations

import logging
import uuid
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from statistics import quantiles

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.core.config import get_settings
from app.models import (BenchmarkResult, BenchmarkRun, Company, CompanyMembership, Role, User)
from app.services import activity, indicators, returns, second_purchase
from app.services.access import CompanyAccess, Permission, require_access
from app.services.activity import Action
from app.services.dev_seed import DEMO_COMPANY_NAME

logger = logging.getLogger("insightflow.benchmark")

MIN_COMPANIES = 10
RUN_DAY = 8                 # Del mes siguiente: da tiempo a subir las últimas ventas.
REPEAT_DAYS = 90
COHORT_DAYS = 90            # Cuántos días de primeras compras entran en la repetición.

SECTORS = {
    "alimentacion": N_("Alimentación y bebidas"),
    "moda": N_("Moda y calzado"),
    "hogar": N_("Hogar y decoración"),
    "belleza": N_("Salud y belleza"),
    "electronica": N_("Electrónica e informática"),
    "deporte": N_("Deporte y ocio"),
    "cultura": N_("Libros, juguetes y regalos"),
    "restauracion": N_("Bares y restaurantes"),
}


@dataclass(frozen=True, slots=True)
class Metric:
    label: str
    definition: str
    money: bool = False


METRICS = {
    "average_order_value": Metric(
        N_("Importe medio por pedido"), N_("Ventas netas del mes entre sus pedidos."), money=True),
    "repeat_90d_pct": Metric(
        N_("Repetición a 90 días"),
        N_("De los clientes que compraron por primera vez en los 90 días que acaban 90 días antes "
        "de que termine el mes, el porcentaje que volvió a comprar otro día en los 90 días "
        "siguientes. Hacen falta 10 clientes.")),
    "return_rate_pct": Metric(
        N_("Tasa de devolución"),
        N_("Devoluciones y anulaciones del mes entre sus ventas. Hacen falta 10 ventas. Aquí, "
        "cuanto menos, mejor.")),
    "growth_pct": Metric(
        N_("Crecimiento frente al año anterior"),
        N_("Cuánto cambian las ventas netas del mes frente al mismo mes un año antes.")),
}


@dataclass(frozen=True, slots=True)
class MetricComparison:
    metric: str
    label: str
    definition: str
    money: bool
    own: Decimal | None
    p25: Decimal | None             # Vacíos los tres: aún no hay bastantes empresas.
    median: Decimal | None
    p75: Decimal | None
    quarter: int | None             # En qué cuarto del grupo queda, de 1 (abajo) a 4.


@dataclass(frozen=True, slots=True)
class CurrencyComparison:
    currency: str
    metrics: list[MetricComparison]


@dataclass(frozen=True, slots=True)
class Comparison:
    sector: str | None              # None: la empresa no participa.
    sectors: list[dict[str, str]]
    month: date | None              # El último calculado; su primer día.
    by_currency: list[CurrencyComparison]


# --- Lo que hace una petición --------------------------------------------------------------

def overview(session: Session, *, access: CompanyAccess) -> Comparison:
    access.require(Permission.VIEW)
    sector = session.get(Company, access.company_id).benchmark_sector
    sectors = [{"id": key, "label": label} for key, label in ((k, _(v)) for k, v in SECTORS.items())]
    month = session.scalar(select(func.max(BenchmarkRun.month)))
    if sector is None or month is None:
        return Comparison(sector, sectors, month, [])
    group = {(r.currency, r.metric): r for r in session.scalars(select(BenchmarkResult).where(
        BenchmarkResult.month == month, BenchmarkResult.sector == sector))}
    result = []
    for currency, own in sorted(company_metrics(session, access, month).items()):
        metrics = []
        for key, metric in METRICS.items():
            found, value = group.get((currency, key)), own.get(key)
            if value is not None:
                value = value.quantize(Decimal("0.01" if metric.money else "0.1"), ROUND_HALF_UP)
            quarter = None
            if found is not None and value is not None:
                quarter = (1 if value < found.p25 else 2 if value < found.median
                           else 3 if value <= found.p75 else 4)
            metrics.append(MetricComparison(
                key, _(metric.label), _(metric.definition), metric.money, value,
                found and found.p25, found and found.median, found and found.p75, quarter))
        result.append(CurrencyComparison(currency, metrics))
    return Comparison(sector, sectors, month, result)


def set_sector(session: Session, *, access: CompanyAccess, sector: str | None) -> None:
    """Entra en la comparación con un sector, o sale con None. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)     # Lo decide el propietario, como D49.
    if sector is not None and sector not in SECTORS:
        raise ValueError(_("elige un sector de la lista"))
    company = session.get(Company, access.company_id)
    if sector == company.benchmark_sector:
        return
    company.benchmark_sector = sector
    activity.record(
        session, company_id=company.id, user_id=access.user_id,
        action=Action.BENCHMARK_LEFT if sector is None else Action.BENCHMARK_JOINED,
        target=company.name, detail=SECTORS.get(sector, ""))
    session.commit()


# --- Las cifras de una empresa -------------------------------------------------------------

def company_metrics(session: Session, access: CompanyAccess,
                    month: date) -> dict[str, dict[str, Decimal]]:
    """Las cifras de un mes completo, por moneda con ventas. Vacío si el mes no lo está: los
    datos tienen que empezar el día 1 o antes y llegar a su último día."""
    end = month.replace(day=monthrange(month.year, month.month)[1])
    covered = indicators.coverage(session, access=access)
    if covered.first_day is None or covered.first_day > month or covered.last_day < end:
        return {}
    summary = indicators.summary(session, access=access, date_from=month, date_to=end,
                                 compare=indicators.Comparison.YEAR)
    result: dict[str, dict[str, Decimal]] = {}
    for block in summary.current.by_currency:
        average = block.average_order_value
        if block.net_sales.value <= 0:
            continue
        figures = result[block.currency] = {}
        if average.available:
            figures["average_order_value"] = average.value
    for change in summary.changes or []:
        if change.currency in result and change.net_sales.available:
            result[change.currency]["growth_pct"] = change.net_sales.value
    for block in returns.summary(session, access=access, date_from=month,
                                 date_to=end).by_currency:
        if block.currency in result and block.rate_pct is not None:
            result[block.currency]["return_rate_pct"] = block.rate_pct

    cohort_end = end - timedelta(days=REPEAT_DAYS)
    cohort_start = cohort_end - timedelta(days=COHORT_DAYS - 1)
    for currency, figures in result.items():
        found = second_purchase.second_purchase(
            session, access=access, currency=currency, date_from=cohort_start,
            date_to=cohort_end)
        # Sin historia anterior, todos parecerían nuevos.
        since = indicators.first_day_in(session, access=access, currency=currency)
        if since is None or since > cohort_start - timedelta(days=REPEAT_DAYS):
            continue
        share = next(h.share_pct for h in found.horizons if h.days == REPEAT_DAYS)
        if share is not None:
            figures["repeat_90d_pct"] = share
    return result


# --- El cálculo del trabajador -------------------------------------------------------------

def run_due(session: Session, *, now: datetime) -> int | None:
    """Calcula el mes anterior si ya toca y no está. Devuelve cuántos grupos ha guardado.

    El trabajador usa el rol propietario, sin las políticas de cada empresa: aquí cada cifra
    se pide con el acceso de su propietario, que filtra por su empresa.
    """
    if now.day < RUN_DAY:
        return None
    month = (now.date().replace(day=1) - timedelta(days=1)).replace(day=1)
    claimed = session.execute(insert(BenchmarkRun).values(month=month).on_conflict_do_nothing()
                              .returning(BenchmarkRun.month)).first()
    if claimed is None:             # Ya está, o lo está haciendo otro trabajador.
        session.rollback()
        return None

    values: dict[tuple[str, str, str], list[Decimal]] = {}
    for sector, company_id, owner_id in _participants(session):
        try:
            with session.begin_nested():
                access = require_access(session, user_id=owner_id, company_id=company_id)
                found = company_metrics(session, access, month)
        except Exception as exc:    # Una empresa no deja sin cálculo a las demás.
            logger.warning("Empresa %s: fuera de la comparación: %s", company_id,
                           type(exc).__name__, extra={"company_id": company_id})
            continue
        for currency, figures in found.items():
            for metric, value in figures.items():
                values.setdefault((sector, currency, metric), []).append(value)

    saved = 0
    for (sector, currency, metric), group in values.items():
        if len(group) < MIN_COMPANIES:
            continue
        p25, median, p75 = (q.quantize(Decimal(1), ROUND_HALF_UP)
                            for q in quantiles(group, n=4, method="inclusive"))
        session.add(BenchmarkResult(month=month, sector=sector, currency=currency, metric=metric,
                                    p25=p25, median=median, p75=p75))
        saved += 1
    session.commit()
    return saved


def _participants(session: Session) -> list[tuple[str, uuid.UUID, uuid.UUID]]:
    """(sector, empresa, propietario) de las que cuentan: no las de ejemplo, las de
    demostración ni las pendientes de borrarse, y una sola por propietario y sector (la más
    antigua), para que nadie forme un grupo con sus propias empresas."""
    query = (select(Company.benchmark_sector, Company.id, CompanyMembership.user_id)
             .join(CompanyMembership, CompanyMembership.company_id == Company.id)
             .where(CompanyMembership.role == Role.OWNER, Company.benchmark_sector.in_(SECTORS),
                    Company.is_example.is_(False), Company.delete_after.is_(None),
                    Company.name != DEMO_COMPANY_NAME)
             .order_by(Company.created_at, Company.id, CompanyMembership.user_id))
    shared = get_settings().shared_account_email
    if shared:
        query = query.where(Company.id.not_in(
            select(CompanyMembership.company_id).join(User, User.id == CompanyMembership.user_id)
            .where(User.email == shared.strip().lower())))
    chosen: list[tuple[str, uuid.UUID, uuid.UUID]] = []
    owners, companies = set(), set()
    for sector, company_id, owner_id in session.execute(query):
        if company_id in companies or (sector, owner_id) in owners:
            continue
        companies.add(company_id)
        owners.add((sector, owner_id))
        chosen.append((sector, company_id, owner_id))
    return chosen
