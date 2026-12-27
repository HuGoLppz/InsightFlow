"""Un informe a medida (D99) como respuesta de la API y como archivo CSV o Excel (D72)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.schemas.custom_reports import ReportOut
from app.services import export
from app.services.custom_reports import FIGURES, GROUPS, FigureKind, Report
from app.services.export import Column, ExportFormat, Kind, Table
from app.services.places import Place
from app.services.imports.countries import country_name

_KINDS = {FigureKind.AMOUNT: Kind.AMOUNT, FigureKind.NUMBER: Kind.NUMBER,
          FigureKind.PERCENT: Kind.NUMBER, FigureKind.DATE: Kind.DATE}


def to_schema(report: Report, page_size: int) -> ReportOut:
    return ReportOut(
        timezone=report.timezone, date_from=report.date_from, date_to=report.date_to,
        page_size=page_size,
        by_currency=[{
            "currency": block.currency, "total_rows": block.total_rows,
            "shown_rows": block.shown_rows, "total": _texts(block.total),
            "rows": [{"groups": [{"key": c.key, "label": c.label, "code": c.code}
                                 for c in row.groups], "values": _texts(row.values)}
                     for row in block.rows],
            "chart": block.chart and {
                "figure": block.chart.figure,
                "points": [{"start": start, "value": _text(value)}
                           for start, value in block.chart.points]},
        } for block in report.by_currency])


def _texts(values: dict) -> dict[str, str | None]:
    return {key: _text(value) for key, value in values.items()}


def _text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    return f"{value:f}" if isinstance(value, Decimal) else str(value)


def table(report: Report, name: str) -> Table:
    """Las filas de todas las monedas y, al final de cada una, su total."""
    definition = report.definition
    columns = []
    for group in definition.groups:
        columns.append(Column(GROUPS[group][0], Kind.TEXT))
        if group == "product":
            columns.append(Column("Código", Kind.TEXT))
    columns += [Column(FIGURES[f].label, _KINDS[FIGURES[f].kind]) for f in definition.figures]
    columns.append(Column("Moneda", Kind.TEXT))
    rows = []
    for block in report.by_currency:
        for row in block.rows:
            cells = []
            for group, cell in zip(definition.groups, row.groups):
                cells.append(cell.label)
                if group == "product":
                    cells.append(cell.code)
            rows.append((*cells, *(row.values[f] for f in definition.figures), block.currency))
        first = len(columns) - len(definition.figures) - 1
        rows.append(("Total", *[None] * (first - 1),
                     *(block.total[f] for f in definition.figures), block.currency))
    return Table(name, columns, rows)


def content(report: Report, fmt: ExportFormat, *, company: str, timezone: str, name: str,
            place: Place, now: datetime) -> bytes:
    sheet = table(report, name)
    if fmt is ExportFormat.CSV:
        return export.to_csv(sheet)
    limited = [("Filas", f"Se muestran {b.shown_rows} de {b.total_rows} en {b.currency}; el total "
                         "es de todas.")
               for b in report.by_currency if b.shown_rows < b.total_rows]
    return export.to_xlsx(sheet, [
        ("Informe", name), ("Empresa", company),
        ("Periodo", f"Del {report.date_from:%d/%m/%Y} al {report.date_to:%d/%m/%Y}"),
        ("Zona horaria", timezone), *_place(place), *limited,
        ("Exportado", f"{now:%d/%m/%Y %H:%M}"),
        *(("Cómo se calcula", f"{FIGURES[f].label}: {FIGURES[f].definition}")
          for f in report.definition.figures)])


def _place(place: Place) -> list[tuple[str, str]]:
    found = []
    if place.country:
        code = place.country.removeprefix("label:")
        found.append(("País", country_name(code) if len(code) == 2 else code))
    if place.region:
        found.append(("Región", place.region.removeprefix("label:")))
    found += [(dimension.label, dimension.missing if key == "none" else key.removeprefix("label:"))
              for dimension, key in place.origins()]
    return found


def filename(report: Report, fmt: ExportFormat, *, company: str, name: str) -> str:
    return export.file_name([company, name, f"{report.date_from}", f"{report.date_to}"], fmt.value)
