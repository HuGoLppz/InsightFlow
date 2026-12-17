"""Piezas comunes de los análisis que recorren las líneas: productos y países.

Como el RFM, y a diferencia del panel, estos análisis no tienen totales
precalculados: agrupan las líneas confirmadas del periodo (índice por empresa y
fecha) en una sola consulta.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Select, cast, func
from sqlalchemy.orm import Session

from app.models import Company, SalesLine
from app.services.access import CompanyAccess
from app.services.indicators import Granularity, period_starts
from app.services.sales import counted_sales_lines


def lines_in_period(session: Session, access: CompanyAccess, date_from: date,
                    date_to: date) -> tuple[ZoneInfo, Select]:
    """Las líneas que cuentan (cargas confirmadas) del periodo, en la zona de la empresa."""
    if date_to < date_from:
        raise ValueError(f"el final del periodo ({date_to:%d/%m/%Y}) es anterior a su inicio "
                         f"({date_from:%d/%m/%Y})")
    query = counted_sales_lines(access)        # Comprueba el permiso de consultar.
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    return tz, query.where(SalesLine.transaction_date >= start, SalesLine.transaction_date < end)


def local_period_start(granularity: Granularity, tz: ZoneInfo):
    """Inicio del día, la semana (lunes) o el mes de cada línea, en la zona de la empresa."""
    local = func.timezone(tz.key, SalesLine.transaction_date)
    return cast(func.date_trunc(granularity.value, local), Date)


def filled_series(rows, date_from: date, date_to: date,
                  granularity: Granularity) -> list[tuple[date, Decimal]]:
    """(inicio, importe) de cada periodo que toca el intervalo; los que no tienen ventas, 0."""
    totals = dict(rows)
    return [(start, totals.get(start, Decimal("0")))
            for start in period_starts(date_from, date_to, granularity)]


def share(part: Decimal, whole: Decimal) -> Decimal | None:
    """Porcentaje con un decimal; None si el total es 0 o negativo (no tendría sentido)."""
    if whole <= 0:
        return None
    return (part * 100 / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)
