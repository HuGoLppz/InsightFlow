"""Archivos CSV y Excel de las tablas de los análisis (D72).

Aquí no se calcula nada: cada tabla llega con las filas que ya da su servicio, y se
escribe con sus números enteros, no redondeados como en pantalla.

- CSV: separado por «;», con coma decimal y BOM, que es lo que abre bien Excel en español. En
  inglés, con «,» y punto decimal; en francés, como en español (D119).
- Excel: una hoja con los datos y otra que dice de qué empresa, periodo y lugar son.
- Un texto que empieza como una fórmula («=1+1») se escribe como texto. Los textos vienen
  de los archivos importados, y Excel ejecutaría la fórmula al abrir el exportado.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app import i18n
from app.i18n import _

# Las filas que caben en una hoja de Excel, sin la cabecera.
MAX_ROWS = 1_048_575

_FORMULA_STARTS = ("=", "+", "-", "@")


class ExportFormat(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"


MEDIA_TYPES = {
    ExportFormat.CSV: "text/csv; charset=utf-8",
    ExportFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class Kind(StrEnum):
    TEXT = "text"
    AMOUNT = "amount"       # Un importe: al menos dos decimales.
    NUMBER = "number"
    DATE = "date"


_EXCEL_FORMATS = {Kind.AMOUNT: "#,##0.00", Kind.DATE: "dd/mm/yyyy"}
_WIDTHS = {Kind.TEXT: 28, Kind.AMOUNT: 16, Kind.NUMBER: 14, Kind.DATE: 16}


@dataclass(frozen=True, slots=True)
class Column:
    title: str
    kind: Kind


@dataclass(frozen=True, slots=True)
class Table:
    name: str                       # Para el nombre del archivo.
    columns: Sequence[Column]
    rows: Sequence[Sequence[str | int | Decimal | date | None]]


def to_csv(table: Table) -> bytes:
    text = (csv_text([[column.title for column in table.columns]])
            + csv_text(table.rows, table.columns))
    return text.encode("utf-8-sig")


def csv_text(rows, columns: Sequence[Column] | None = None) -> str:
    """Las filas como texto CSV. Con `columns`, con su formato y a prueba de fórmulas; sin
    ellas, tal cual: es para las cabeceras, que son nuestras."""
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=i18n.csv_delimiter(), lineterminator="\r\n")
    for row in rows:
        writer.writerow(row if columns is None else
                        [_csv_value(value, column.kind)
                         for value, column in zip(row, columns, strict=True)])
    return out.getvalue()


def _csv_value(value, kind: Kind) -> str:
    if value is None:
        return ""
    if kind is Kind.TEXT:
        # El apóstrofo es la forma de decirle a Excel que lo que sigue es texto.
        return "'" + value if value.lstrip().startswith(_FORMULA_STARTS) else value
    if kind is Kind.DATE:
        return value.isoformat()
    whole, _point, decimals = f"{Decimal(value):f}".partition(".")
    decimals = decimals.rstrip("0")
    if kind is Kind.AMOUNT:
        decimals = decimals.ljust(2, "0")
    return f"{whole}{i18n.decimal_point()}{decimals}" if decimals else whole


def to_xlsx(table: Table, information: Sequence[tuple[str, str]]) -> bytes:
    book = Workbook(write_only=True)
    data = book.create_sheet(_("Datos"))
    data.freeze_panes = "A2"
    for number, column in enumerate(table.columns, start=1):
        data.column_dimensions[get_column_letter(number)].width = _WIDTHS[column.kind]
    data.append([_text_cell(data, column.title, bold=True) for column in table.columns])
    for row in table.rows:
        data.append([_excel_cell(data, value, column.kind)
                     for value, column in zip(row, table.columns, strict=True)])
    info = book.create_sheet(_("Información"))
    info.column_dimensions["A"].width, info.column_dimensions["B"].width = 24, 100
    for name, value in information:
        info.append([_text_cell(info, name, bold=True), _text_cell(info, value)])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _excel_cell(sheet, value, kind: Kind):
    if value is None:
        return None
    if kind is Kind.TEXT:
        return _text_cell(sheet, value)
    cell = WriteOnlyCell(sheet, value=value)
    if kind in _EXCEL_FORMATS:
        cell.number_format = _EXCEL_FORMATS[kind]
    return cell


def _text_cell(sheet, text: str, *, bold: bool = False):
    # Excel no admite los caracteres de control: con uno, no abriría el archivo.
    cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", text))
    cell.data_type = "s"            # openpyxl toma por fórmula lo que empieza por «=».
    if bold:
        cell.font = Font(bold=True)
    return cell


def file_name(parts: Sequence[str | None], extension: str) -> str:
    """«tienda-centro_productos_eur_2026-03-01_2026-03-31.csv»: sin tildes ni símbolos, que
    no valen en todos los sistemas."""
    return "_".join(filter(None, (_slug(part) for part in parts if part))) + f".{extension}"


def _slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.removeprefix("label:")).encode("ascii", "ignore")
    return re.sub(r"[^a-z0-9]+", "-", plain.decode().lower()).strip("-")[:40].strip("-")
