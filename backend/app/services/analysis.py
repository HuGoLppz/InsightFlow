"""Piezas comunes de los análisis que recorren las líneas: productos, categorías y países.

Como el RFM, y a diferencia del panel, estos análisis no tienen totales
precalculados: agrupan las líneas confirmadas del periodo (índice por empresa y
fecha) en una sola consulta.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Company, SalesLine
from app.services.access import CompanyAccess
from app.services.indicators import Granularity, bucket_start, check_period, period_starts
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines


def lines_in_period(session: Session, access: CompanyAccess, date_from: date,
                    date_to: date, place: Place = EVERYWHERE) -> tuple[ZoneInfo, Select]:
    """Las líneas que cuentan (cargas confirmadas) del periodo, en la zona de la empresa; con
    `place`, solo las de ese lugar (D67)."""
    check_period(date_from, date_to)
    query = place.limit(counted_sales_lines(access))     # Comprueba el permiso de consultar.
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    return tz, query.where(SalesLine.transaction_date >= start, SalesLine.transaction_date < end)


def local_period_start(granularity: Granularity, tz: ZoneInfo, week_start: int = 0):
    """Inicio del día, la semana o el mes de cada línea, en la zona de la empresa."""
    return bucket_start(granularity, func.timezone(tz.key, SalesLine.transaction_date), week_start)


def more_work_memory(session: Session) -> None:
    """Para los análisis que agrupan y ordenan cientos de miles de líneas: con los 4 MB de
    serie, PostgreSQL ordena en disco y tarda el doble. Solo hasta el final de la transacción."""
    session.execute(select(func.set_config("work_mem", "64MB", True)))


def filled_series(rows, date_from: date, date_to: date,
                  granularity: Granularity, week_start: int = 0) -> list[tuple[date, Decimal]]:
    """(inicio, importe) de cada periodo que toca el intervalo; los que no tienen ventas, 0."""
    totals = dict(rows)
    return [(start, totals.get(start, Decimal("0")))
            for start in period_starts(date_from, date_to, granularity, week_start)]


def months_before(day: date, months: int) -> date:
    """El mismo día unos meses antes; si ese mes es más corto, su último día (como en pantalla)."""
    total = day.year * 12 + day.month - 1 - months
    year, month = total // 12, total % 12 + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))


def share(part: Decimal, whole: Decimal) -> Decimal | None:
    """Porcentaje con un decimal; None si el total es 0 o negativo (no tendría sentido)."""
    if whole <= 0:
        return None
    return (part * 100 / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)


def most_frequent_forms(rows) -> dict:
    """De filas (grupo, forma, veces, última fecha), la forma más frecuente de cada grupo; si
    empatan, la más reciente y después la primera por orden alfabético, como en D35."""
    best: dict = {}
    for group, form, times, last in sorted(rows, key=lambda row: row[1]):
        if group not in best or (times, last) > best[group][1]:
            best[group] = (form, (times, last))
    return {group: form for group, (form, _) in best.items()}
