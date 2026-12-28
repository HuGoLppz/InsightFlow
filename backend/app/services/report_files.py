"""Un informe a medida (D99) como respuesta de la API y como archivo CSV o Excel (D72)."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal

from app.i18n import _, day
from app.schemas.custom_reports import ReportOut
from app.services import compare, export
from app.services.custom_reports import FIGURES, GROUPS, Differences, FigureKind, Report
from app.services.export import Column, ExportFormat, Kind, Table
from app.services.places import Place
from app.services.imports.countries import country_name

_KINDS = {FigureKind.AMOUNT: Kind.AMOUNT, FigureKind.NUMBER: Kind.NUMBER,
          FigureKind.PERCENT: Kind.NUMBER, FigureKind.DATE: Kind.DATE}


_TIMES = ("day", "week", "month", "quarter", "year")


def to_schema(report: Report, page_size: int) -> ReportOut:
    return ReportOut(
        timezone=report.timezone, date_from=report.date_from, date_to=report.date_to,
        page_size=page_size, comparison=report.comparison and asdict(report.comparison),
        by_currency=[{
            "currency": block.currency, "total_rows": block.total_rows,
            "shown_rows": block.shown_rows, "total": _texts(block.total),
            **{f"total_{name}": values
               for name, values in _differences(block.total_differences).items()},
            "rows": [{"groups": [{"key": c.key, "label": c.label, "code": c.code,
                                  "compared_with": c.compared_with}
                                 for c in row.groups], "values": _texts(row.values),
                      **_differences(row.differences)}
                     for row in block.rows],
            "chart": block.chart and {
                "figure": block.chart.figure,
                "points": [{"start": start, "value": _text(value)}
                           for start, value in block.chart.points]},
        } for block in report.by_currency])


def _differences(found: Differences | None) -> dict:
    return {name: found and _texts(getattr(found, name))
            for name in ("previous", "change", "change_pct")}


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
    comparing = report.comparison is not None and report.comparison.date_from is not None
    compared = definition.compared_figures
    columns = []

    def figures(values: dict, differences: Differences | None) -> list:
        cells = []
        for f in definition.figures:
            cells.append(values[f])
            if differences and f in compared:
                cells += [differences.previous[f], differences.change[f]]
                if FIGURES[f].kind is not FigureKind.PERCENT:
                    cells.append(compare.rounded(differences.change_pct[f]))
        return cells

    for group in definition.groups:
        columns.append(Column(_(GROUPS[group][0]), Kind.TEXT))
        if group == "product":
            columns.append(Column(_("Código"), Kind.TEXT))
        if comparing and group in _TIMES:
            columns.append(Column(_("Comparado con"), Kind.TEXT))
    groups = len(columns)
    for f in definition.figures:
        title, kind = _(FIGURES[f].label), _KINDS[FIGURES[f].kind]
        columns.append(Column(title, kind))
        if comparing and f in compared:
            # Un porcentaje se compara en puntos: no tiene variación en %.
            columns += compare.columns(title, kind)[:2 if FIGURES[f].kind is FigureKind.PERCENT else 3]
    columns.append(Column(_("Moneda"), Kind.TEXT))
    rows = []
    for block in report.by_currency:
        for row in block.rows:
            cells = []
            for group, cell in zip(definition.groups, row.groups):
                cells.append(cell.label)
                if group == "product":
                    cells.append(cell.code)
                if comparing and group in _TIMES:
                    cells.append(cell.compared_with)
            rows.append((*cells, *figures(row.values, row.differences), block.currency))
        rows.append((_("Total"), *[None] * (groups - 1),
                     *figures(block.total, block.total_differences), block.currency))
    return Table(name, columns, rows)


def content(report: Report, fmt: ExportFormat, *, company: str, timezone: str, name: str,
            place: Place, now: datetime) -> bytes:
    sheet = table(report, name)
    if fmt is ExportFormat.CSV:
        return export.to_csv(sheet)
    limited = [(_("Filas"), _("Se muestran {shown} de {total} en {currency}; el total es de todas.",
                            shown=b.shown_rows, total=b.total_rows, currency=b.currency))
               for b in report.by_currency if b.shown_rows < b.total_rows]
    return export.to_xlsx(sheet, [
        (_("Informe"), name), (_("Empresa"), company),
        (_("Periodo"), _("Del {start} al {end}", start=day(report.date_from), end=day(report.date_to))),
        (_("Zona horaria"), timezone), *_place(place), *limited,
        *(compare.described(report.comparison) if report.comparison else []),
        (_("Exportado"), f"{day(now)} {now:%H:%M}"),
        *((_("Cómo se calcula"), f"{_(FIGURES[f].label)}: {_(FIGURES[f].definition)}")
          for f in report.definition.figures)])


def _place(place: Place) -> list[tuple[str, str]]:
    found = []
    if place.country:
        code = place.country.removeprefix("label:")
        found.append((_("País"), country_name(code) if len(code) == 2 else code))
    if place.region:
        found.append((_("Región"), place.region.removeprefix("label:")))
    found += [(dimension.label, dimension.missing if key == "none" else key.removeprefix("label:"))
              for dimension, key in place.origins()]
    return found


def filename(report: Report, fmt: ExportFormat, *, company: str, name: str) -> str:
    return export.file_name([company, name, f"{report.date_from}", f"{report.date_to}"], fmt.value)
