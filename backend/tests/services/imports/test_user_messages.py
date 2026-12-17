"""Mensajes del importador para el usuario (revisión de la experiencia, entrada 47).

Solo cambia el texto: qué se importa y qué incidencias hay sigue igual.
"""

import pytest

from app.services.imports.pipeline import ImportSummary, SourceFormatError, _check_columns, _summary_notes
from app.services.imports.profiles import load_builtin_profile

TPV = load_builtin_profile("tpv_tienda")


def notes(**counts) -> dict[str, str]:
    summary = ImportSummary(file_name="ventas.csv", file_sha256="abc", **counts)
    return {note.code: note.message for note in _summary_notes(summary, TPV)}


def test_one_of_each_is_written_in_singular():
    messages = notes(rows_empty=1, rows_duplicate_line_id=1, lines_without_customer=1,
                     lines_with_forced_sign=1, product_refs_uppercased=1,
                     cancellations_without_prior_sale=1)

    assert messages == {
        "empty_rows": "1 fila completamente vacía descartada.",
        "duplicate_line_ids": "1 fila descartada por ser copia exacta de otra con el mismo "
                              "identificador de línea.",
        "lines_without_customer": "1 línea sin cliente: se importa, pero no participa en los "
                                  "análisis por cliente ni en RFM.",
        "forced_sign": "1 línea con el signo cambiado por una regla del perfil (por ejemplo, "
                       "devoluciones exportadas en positivo).",
        "product_refs_uppercased": "1 código de producto pasado a mayúsculas para unificarlo.",
        "cancellations_without_prior_sale": "1 cancelación sin una venta previa del mismo cliente "
                                            "y producto en el archivo: resta en su propia fecha.",
    }


def test_several_are_written_in_plural():
    messages = notes(rows_empty=2, lines_without_customer=3, product_refs_uppercased=4)

    assert messages["empty_rows"] == "2 filas completamente vacías descartadas."
    assert messages["lines_without_customer"] == (
        "3 líneas sin cliente: se importan, pero no participan en los análisis por cliente ni en RFM.")
    assert messages["product_refs_uppercased"] == (
        "4 códigos de producto pasados a mayúsculas para unificarlos.")


def test_messages_do_not_cite_internal_decision_numbers():
    unknown_tax = load_builtin_profile("online_retail")
    summary = ImportSummary(file_name="x", file_sha256="x", rows_duplicate_line_id=2,
                            product_refs_uppercased=2, cancellations_without_prior_sale=2)
    for note in _summary_notes(summary, unknown_tax):
        assert "(D" not in note.message, note.message


def test_missing_columns_suggest_checking_the_profile():
    with pytest.raises(SourceFormatError) as error:
        _check_columns(["1", "2"], TPV)

    message = str(error.value)
    assert message.startswith("Faltan columnas en el archivo: Id línea, Ticket, Fecha")
    assert f"¿Es un archivo del tipo que espera el perfil «{TPV.name}»?" in message


def test_counts_group_thousands_like_the_rest_of_the_screen():
    messages = notes(lines_without_customer=135080, product_refs_uppercased=1031)

    assert messages["lines_without_customer"].startswith("135.080 líneas sin cliente")
    assert messages["product_refs_uppercased"].startswith("1.031 códigos de producto")
