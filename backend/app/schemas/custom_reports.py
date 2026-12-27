"""Formato de los informes a medida en la API (D99)."""

from datetime import date

from pydantic import BaseModel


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


class ReportRowOut(BaseModel):
    groups: list[ReportCellOut]
    values: dict[str, str | None]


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
    total_rows: int
    shown_rows: int
    chart: ReportChartOut | None


class ReportOut(BaseModel):
    timezone: str
    date_from: date
    date_to: date
    page_size: int
    by_currency: list[CurrencyReportOut]
