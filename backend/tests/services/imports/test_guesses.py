"""Cómo están escritos los números y las fechas de una columna, deducido de sus valores (D133)."""

import openpyxl
import pytest

from app.services.imports.guesses import date_formats, decimal_separator
from app.services.imports.inspection import inspect_file


@pytest.mark.parametrize(("values", "expected"), [
    (["10,00", "1.234,50"], ","),
    (["12,40 €", "-3,5"], ","),
    (["10.50", "1,234.50"], "."),
    (["10", "25"], "."),                # Sin decimales: da igual.
    (["1.234", "2.500"], None),         # ¿Miles o tres decimales? No se adivina.
    (["10,00", "10.50"], None),         # Los dos: tampoco.
    ([], "."),
])
def test_the_decimal_separator_comes_from_the_values(values, expected):
    assert decimal_separator(values) == expected


@pytest.mark.parametrize(("values", "expected"), [
    (["31/01/2025", "02/01/2025"], ["%d/%m/%Y"]),
    (["01/31/2025"], ["%m/%d/%Y"]),
    (["02/01/2025", "03/04/2025"], ["%d/%m/%Y", "%m/%d/%Y"]),   # No se puede saber: se pregunta.
    (["2025-01-31", "2025-02-01 10:30"], [""]),
    (["31.01.2025"], ["%d.%m.%Y"]),
    (["ayer"], []),
    # Una que no se lee de ninguna manera no dice nada de las demás: dará su error al importar.
    (["2025-01-31", "2025-02-30"], [""]),
    (["31/01/2025", "99/99/2025"], ["%d/%m/%Y"]),
    (["02/01/2025", "99/99/2025"], ["%d/%m/%Y", "%m/%d/%Y"]),
    (["31/01/2025", "01/31/2025"], []),     # Se contradicen: se pregunta.
    (["2025-01-31", "ayer", "hoy"], []),    # Casi nada son fechas.
    ([], []),
])
def test_the_date_formats_are_those_that_read_every_date(values, expected):
    assert date_formats(values) == expected


def test_the_inspection_says_it_for_each_column(tmp_path):
    path = tmp_path / "ventas.csv"
    path.write_text("Fecha;Total;Cliente;Peso\n31/01/2025;1.234,50;Ana;1.234\n02/01/2025;8,00;Luis;2.500\n",
                    encoding="utf-8")

    formats = inspect_file(path).column_formats

    assert formats["Fecha"].dates == ["%d/%m/%Y"]
    assert (formats["Total"].numeric, formats["Total"].decimal) == (True, ",")
    assert (formats["Peso"].numeric, formats["Peso"].decimal, formats["Peso"].ambiguous) == (True, None, True)
    assert (formats["Cliente"].numeric, formats["Cliente"].dates) == (False, [])


def test_the_real_numbers_and_dates_of_an_excel_leave_no_doubt(tmp_path):
    from datetime import datetime
    book = openpyxl.Workbook()
    book.active.append(["Fecha", "Peso"])
    book.active.append([datetime(2025, 2, 1), 1.234])
    book.active.append([datetime(2025, 3, 2), 2.5])
    path = tmp_path / "ventas.xlsx"
    book.save(path)

    formats = inspect_file(path).column_formats

    assert formats["Fecha"].dates == [""]
    assert (formats["Peso"].numeric, formats["Peso"].decimal, formats["Peso"].ambiguous) == (True, None, False)
