"""El año propio de una empresa (D114): empieza el día 1 del mes que se elija.

El año se llama por el año natural en el que empieza; si no empieza en enero, «2026-27».
"""

from __future__ import annotations

from datetime import date


def company_year(day: date, start_month: int) -> int:
    return day.year if day.month >= start_month else day.year - 1


def months_of_year(year: int, start_month: int) -> list[date]:
    """El primer día de cada uno de los doce meses de ese año, en su orden."""
    return [date(year + (start_month - 1 + index) // 12, (start_month - 1 + index) % 12 + 1, 1)
            for index in range(12)]


def year_label(year: int, start_month: int) -> str:
    return str(year) if start_month == 1 else f"{year}-{(year + 1) % 100:02d}"
