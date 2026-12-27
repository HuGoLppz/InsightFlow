"""Coste y margen de las ventas (D79).

- El coste de cada línea lleva su signo: margen = ventas netas con coste − su coste.
- Solo se calcula con las líneas que traen coste; las demás ni se reparten ni se estiman.
- Solo se enseña si al menos el 50 % de las ventas netas del periodo y moneda (o del producto,
  categoría, tienda…) trae coste, y siempre con ese porcentaje, su cobertura.
- Si la empresa no tiene ningún coste, los análisis no dicen nada de márgenes (`has_costs`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, func, literal, select
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import BatchStatus, ImportBatch, SalesBucket, SalesLine
from app.services import indicators
from app.services.access import CompanyAccess, Permission
from app.services.analysis import share
from app.services.indicators import NET_SALES_TYPES, Granularity
from app.services.places import Place

DEFINITION = N_("Margen = ventas netas − coste, solo con las líneas que traen su coste; en %, sobre "
              "esas ventas. Solo se enseña si al menos el 50 % de las ventas netas tiene coste, y "
              "ese porcentaje va al lado (D79).")

_ZERO = Decimal("0")


@dataclass(frozen=True, slots=True)
class Margin:
    available: bool
    cost: Decimal | None
    margin: Decimal | None
    margin_pct: Decimal | None
    coverage_pct: Decimal | None    # Parte de las ventas netas que trae coste, de 0 a 100.
    reason: str | None


def margin_of(net: Decimal, costed_net: Decimal, cost: Decimal, costed_lines: int) -> Margin:
    """El margen de unas ventas netas, de las que `costed_net` traen coste."""
    if not costed_lines:
        return _unavailable(_ZERO, _("ninguna venta tiene coste"))
    if net <= 0:
        return _unavailable(None, _("las ventas netas son 0 o negativas: no se puede saber qué "
                                  "parte tiene coste"))
    # Una devolución sin coste puede dejar las ventas con coste por encima del total: es 100.
    coverage = min(max(costed_net * 100 / net, _ZERO), Decimal(100)).quantize(
        Decimal("0.1"), ROUND_DOWN)
    if costed_net * 2 < net:
        return _unavailable(coverage, _("solo el {percent} % de las ventas tiene coste; hace "
                                        "falta al menos el 50 %", percent=int(coverage)))
    margin = costed_net - cost
    return Margin(True, cost, margin, share(margin, costed_net), coverage, None)


def total(net: Decimal, rows) -> Margin:
    """El margen de la suma de varios grupos, con las columnas de `line_columns`."""
    return margin_of(net, sum((r.costed_net for r in rows), _ZERO),
                     sum((r.cost for r in rows), _ZERO), sum(r.costed_lines for r in rows))


def definitions(present: bool) -> dict[str, str]:
    return {"margin": _(DEFINITION)} if present else {}


def _unavailable(coverage: Decimal | None, reason: str) -> Margin:
    return Margin(False, None, None, None, coverage, reason)


def line_columns() -> tuple:
    """Las tres columnas que hacen falta de cualquier consulta de líneas agrupada."""
    costed = and_(SalesLine.cost_amount.is_not(None), SalesLine.line_type.in_(NET_SALES_TYPES))
    return (func.coalesce(func.sum(SalesLine.amount).filter(costed), literal(_ZERO))
            .label("costed_net"),
            func.coalesce(func.sum(SalesLine.cost_amount).filter(costed), literal(_ZERO))
            .label("cost"),
            func.count().filter(costed).label("costed_lines"))


def sortable(net, costed_net, cost, costed_lines):
    """El margen en SQL, para ordenar: sin dato donde `margin_of` no lo da."""
    return case((and_(costed_lines > 0, net > 0, costed_net * 2 >= net), costed_net - cost))


def has_costs(session: Session, access: CompanyAccess) -> bool:
    """Si alguna venta confirmada de la empresa trae coste, de cualquier fecha."""
    access.require(Permission.VIEW)
    return session.scalar(select(
        select(SalesBucket.company_id)
        .join(ImportBatch, (ImportBatch.id == SalesBucket.import_batch_id)
              & (ImportBatch.company_id == SalesBucket.company_id))
        .where(SalesBucket.company_id == access.company_id,
               ImportBatch.status == BatchStatus.CONFIRMED,
               SalesBucket.costed_line_count > 0).exists()))


def of_period(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
              place: Place) -> dict[str, Margin]:
    """El margen de cada moneda de un periodo del panel. Sin filtro, de los totales por tramos."""
    tz = indicators._company_timezone(session, access)
    query, source, columns = _source(access, place, tz, date_from, date_to)
    rows = session.execute(query.with_only_columns(source.currency, *columns)
                           .group_by(source.currency)).all()
    return {currency: margin_of(*figures) for currency, *figures in rows}


def evolution(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
              granularity: Granularity, place: Place) -> dict[tuple[str, date], Margin]:
    """El margen de cada día, semana o mes con ventas, por moneda."""
    tz = indicators._company_timezone(session, access)
    query, source, columns = _source(access, place, tz, date_from, date_to)
    moment = source.transaction_date if place else source.bucket_start
    bucket = indicators.bucket_start(granularity, func.timezone(tz.key, moment),
                                     indicators.week_start_of(session, access))
    rows = session.execute(query.with_only_columns(source.currency, bucket, *columns)
                           .group_by(source.currency, bucket)).all()
    return {(currency, start): margin_of(*figures) for currency, start, *figures in rows}


def _source(access: CompanyAccess, place: Place, tz: ZoneInfo, date_from: date, date_to: date):
    """De dónde salen ventas netas, ventas con coste, coste y líneas con coste."""
    if place:
        net = func.coalesce(func.sum(SalesLine.amount)
                            .filter(SalesLine.line_type.in_(NET_SALES_TYPES)), literal(_ZERO))
        return (indicators._lines_of(access, place, tz, date_from, date_to), SalesLine,
                (net, *line_columns()))
    query = indicators._in_period(indicators._counted(SalesBucket, access), SalesBucket, tz,
                                  date_from, date_to).where(SalesBucket.net_line_count > 0)
    return query, SalesBucket, (func.sum(SalesBucket.net_amount),
                                func.sum(SalesBucket.costed_net_amount),
                                func.sum(SalesBucket.cost_amount),
                                func.sum(SalesBucket.costed_line_count))
