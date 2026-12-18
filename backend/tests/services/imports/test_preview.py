"""Probar un perfil con las primeras filas de un archivo, sin guardar nada (tarea 2 del asistente).

La vista previa usa el mismo motor que la importación: con un archivo corto, da
exactamente las mismas líneas e incidencias que importarlo entero.
"""

from pathlib import Path

import pytest

from app.services.imports.pipeline import run_import
from app.services.imports.preview import preview_import
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.source import SourceFormatError

EXAMPLES = Path(__file__).resolve().parents[3] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV = load_builtin_profile("tpv_tienda")


def simple_profile(**overrides) -> ImportProfile:
    data = {
        "name": "Prueba",
        "columns": {"transaction_date": "Fecha", "document_id": "Doc", "external_line_id": "Linea",
                    "quantity": "Uds", "unit_price": "Precio"},
        "currency": "EUR",
        "timezone": "Europe/Madrid",
        "classification_rules": [{"line_type": "sale", "description": "Venta"}],
    }
    return ImportProfile(**(data | overrides))


def write_rows(tmp_path: Path, count: int, extra: str = "") -> Path:
    path = tmp_path / "ventas.csv"
    body = "".join(f"2025-06-14,T{n},L{n},1,5\n" for n in range(count))
    path.write_text("Fecha,Doc,Linea,Uds,Precio\n" + body + extra, encoding="utf-8")
    return path


def test_a_short_file_previews_exactly_as_it_would_import():
    full = run_import(TPV_CASES, TPV)

    preview = preview_import(TPV_CASES, TPV)

    assert preview.lines == full.lines
    assert preview.issues == full.issues
    assert (preview.summary.rows_read, preview.summary.rows_imported) == (16, 9)
    assert preview.complete is True


def test_only_the_first_rows_are_previewed(tmp_path):
    path = write_rows(tmp_path, 30)

    preview = preview_import(path, simple_profile(), rows=10)

    assert (preview.summary.rows_read, len(preview.lines), preview.complete) == (10, 10, False)
    assert [line.source_row_number for line in preview.lines] == list(range(2, 12))


def test_a_file_with_exactly_the_previewed_rows_is_complete(tmp_path):
    path = write_rows(tmp_path, 10)

    assert preview_import(path, simple_profile(), rows=10).complete is True


def test_repeated_line_ids_are_only_looked_for_in_the_previewed_rows(tmp_path):
    # La fila 13 repite el identificador de la 2 con otros datos: en la importación,
    # las dos serían error; la vista previa no la ve y no marca la 2.
    path = write_rows(tmp_path, 11, extra="2025-06-14,T99,L0,9,9\n")

    preview = preview_import(path, simple_profile(), rows=10)

    assert not [issue for issue in preview.issues if issue.code == "conflicting_line_id"]
    assert len(run_import(path, simple_profile()).issues_with_level("error")) == 2


def test_a_profile_without_classification_rules_shows_every_line_as_other(tmp_path):
    # D38: por eso el asistente tiene que preguntar qué es una venta.
    path = write_rows(tmp_path, 2)

    preview = preview_import(path, simple_profile(classification_rules=[]))

    assert {line.line_type for line in preview.lines} == {"other"}
    assert {issue.code for issue in preview.issues if issue.row} == {"unclassified_line"}


def test_missing_columns_are_explained(tmp_path):
    path = write_rows(tmp_path, 2)

    with pytest.raises(SourceFormatError, match="Faltan columnas en el archivo: Cliente"):
        preview_import(path, simple_profile(columns=simple_profile().columns | {"customer_ref": "Cliente"}))
