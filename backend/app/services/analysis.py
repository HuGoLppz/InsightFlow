"""Piezas comunes de los análisis que recorren las líneas: productos, categorías y países.

Como el RFM, y a diferencia del panel, estos análisis no tienen totales
precalculados: agrupan las líneas confirmadas del periodo (índice por empresa y
fecha) en una sola consulta.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Select, cast, func, literal_column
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


# --- Textos libres del archivo: categorías y regiones (D55 y D56) -----------------

NO_TEXT = "none"
_LABEL = "label:"


def text_key(column):
    """El texto sin distinguir mayúsculas ni espacios sobrantes: lo que se agrupa junto (D55)."""
    # Constantes y no parámetros: la expresión se repite en SELECT y en GROUP BY.
    one_space = func.regexp_replace(column, literal_column(r"'\s+'"), literal_column("' '"),
                                    literal_column("'g'"))
    return func.lower(func.btrim(one_space))


def group_key(text: str | None) -> str:
    """La clave de la API de un grupo: «label:<texto agrupado>», o «none» si no hay texto."""
    return NO_TEXT if text is None else _LABEL + text


def group_text(key: str, message: str) -> str | None:
    """El texto agrupado de una clave de la API; None es «sin texto». `message`, si no vale."""
    if key == NO_TEXT:
        return None
    text = key.removeprefix(_LABEL)
    if not key.startswith(_LABEL) or not text:
        raise ValueError(message)
    return text


def most_frequent_forms(rows) -> dict:
    """De filas (grupo, forma, veces, última fecha), la forma más frecuente de cada grupo; si
    empatan, la más reciente y después la primera por orden alfabético, como en D35."""
    best: dict = {}
    for group, form, times, last in sorted(rows, key=lambda row: row[1]):
        if group not in best or (times, last) > best[group][1]:
            best[group] = (form, (times, last))
    return {group: form for group, (form, _) in best.items()}
