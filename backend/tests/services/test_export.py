"""Los archivos exportados: textos seguros, números y fechas (D72). Sin base de datos."""

import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app.services import export
from app.services.export import Column, Kind, Table

COLUMNS = [Column("Producto", Kind.TEXT), Column("Unidades", Kind.NUMBER),
           Column("Ventas netas", Kind.AMOUNT), Column("Última compra", Kind.DATE)]


def table(*rows) -> Table:
    return Table("productos", COLUMNS, list(rows))


def read_csv(content: bytes) -> list[list[str]]:
    assert content.startswith(b"\xef\xbb\xbf")      # Con BOM, Excel lee bien las tildes.
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


def read_xlsx(content: bytes, sheet="Datos"):
    return load_workbook(io.BytesIO(content))[sheet]


def test_csv_uses_spanish_numbers_and_iso_dates():
    rows = read_csv(export.to_csv(table(
        ("Té; «verde»", Decimal("3.000"), Decimal("1234.5000"), date(2026, 3, 1)),
        ("Sin unidades", None, Decimal("-0.1234"), date(2026, 3, 2)))))

    assert rows == [["Producto", "Unidades", "Ventas netas", "Última compra"],
                    ["Té; «verde»", "3", "1234,50", "2026-03-01"],
                    ["Sin unidades", "", "-0,1234", "2026-03-02"]]


@pytest.mark.parametrize("text", ["=1+1", "+34600", "-2", "@SUM(A1)", "\t=1+1", "  =1+1"])
def test_a_text_that_looks_like_a_formula_stays_a_text(text):
    data = table((text, Decimal(1), Decimal(1), date(2026, 3, 1)))

    assert read_csv(export.to_csv(data))[1][0] == "'" + text
    cell = read_xlsx(export.to_xlsx(data, []))["A2"]
    assert (cell.value, cell.data_type) == (text, "s")


def test_xlsx_keeps_numbers_dates_and_codes():
    sheet = read_xlsx(export.to_xlsx(
        table(("00123", None, Decimal("1234.5000"), date(2026, 3, 1))), []))

    assert [c.value for c in sheet[1]] == ["Producto", "Unidades", "Ventas netas", "Última compra"]
    assert sheet["A2"].value == "00123"             # Los ceros de delante no se pierden.
    assert sheet["B2"].value is None
    assert (sheet["C2"].value, sheet["C2"].data_type) == (1234.5, "n")
    assert sheet["D2"].value.date() == date(2026, 3, 1)


def test_xlsx_information_sheet_and_characters_excel_rejects():
    content = export.to_xlsx(table(("Taza\x07 azul", None, Decimal(1), date(2026, 3, 1))),
                             [("Empresa", "=Tienda"), ("Moneda", "EUR")])

    assert read_xlsx(content)["A2"].value == "Taza azul"
    info = read_xlsx(content, "Información")
    assert [[c.value for c in row] for row in info] == [["Empresa", "=Tienda"], ["Moneda", "EUR"]]
    assert info["B1"].data_type == "s"


def test_file_name_is_safe():
    assert (export.file_name(["Peluquería «Núñez»/2", "clientes", "EUR", "label:Channel Islands", None], "csv")
            == "peluqueria-nunez-2_clientes_eur_channel-islands.csv")
