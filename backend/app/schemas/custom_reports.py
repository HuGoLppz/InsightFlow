"""Formato de los informes a medida en la API (D99)."""

from datetime import date

from pydantic import BaseModel

from app.schemas.compare import OtherPeriodOut


class ReportOptionOut(BaseModel):
    id: str
    label: str


class ReportFigureOut(ReportOptionOut):
    kind: str
    definition: str
    without: list[str]      # Agrupaciones con las que no se ofrece.
    why: str


class ReportTemplateOut(BaseModel):
    id: str
    name: str
    description: str
    groups: list[str]
    figures: list[str]
    sort: str
    direction: str
    period: str
    rows: int | None


class ReportCatalogOut(BaseModel):
    groups: list[ReportOptionOut]
    time_groups: list[str]
    figures: list[ReportFigureOut]
    templates: list[ReportTemplateOut]
    max_figures: int
    max_rows: int


class ReportCellOut(BaseModel):
    key: str | None
    label: str
    code: str | None
    compared_with: str | None = None    # Un día o un mes: con cuál del otro periodo (D120).


class ReportRowOut(BaseModel):
    groups: list[ReportCellOut]
    values: dict[str, str | None]
    # Solo si se compara con otro periodo (D120): cada cifra de entonces y cuánto ha cambiado.
    previous: dict[str, str | None] | None = None
    change: dict[str, str | None] | None = None
    change_pct: dict[str, str | None] | None = None


class ReportPointOut(BaseModel):
    start: date
    value: str | None


class ReportChartOut(BaseModel):
    figure: str
    points: list[ReportPointOut]


class CurrencyReportOut(BaseModel):
    currency: str
    rows: list[ReportRowOut]
    total: dict[str, str | None]
    total_previous: dict[str, str | None] | None = None
    total_change: dict[str, str | None] | None = None
    total_change_pct: dict[str, str | None] | None = None
    total_rows: int
    shown_rows: int
    chart: ReportChartOut | None


class ReportOut(BaseModel):
    timezone: str
    date_from: date
    date_to: date
    page_size: int
    comparison: OtherPeriodOut | None = None
    by_currency: list[CurrencyReportOut]
