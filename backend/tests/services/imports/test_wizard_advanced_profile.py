"""El perfil con opciones avanzadas que genera el asistente clasifica como dice D64.

El JSON es el que produce el frontend: newProfile.test.ts comprueba que genera
exactamente ese, y aquí se importa un archivo con él.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile

DEFINITION = json.loads((Path(__file__).parents[2] / "fixtures" / "wizard_advanced_profile.json")
                        .read_text(encoding="utf-8"))


def test_status_first_then_reference_then_returns_and_sales(tmp_path):
    path = tmp_path / "ventas.csv"
    path.write_text("Pedido,Fecha,Ref,Uds,Precio,País\n"
                    "1,2026-03-01,A1,2,10,EIRE\n"
                    "1,2026-03-01,ENV-24H,1,5,España\n"
                    "1,2026-03-01,VALE,-1,3,Sin especificar\n"
                    "C2,2026-03-02,POST,1,5,España\n"
                    "CR3,2026-03-03,A1,1,10,España\n"
                    "CR3,2026-03-03,post,1,5,España\n"
                    "4,2026-03-04,A1,-1,10,España\n"
                    "4,2026-03-05,A1,-1,9,España\n", encoding="utf-8")
    result = run_import(path, ImportProfile.model_validate(DEFINITION))

    assert [(line.line_type, line.amount) for line in result.lines] == [
        ("sale", Decimal(20)),
        ("shipping", Decimal(5)),
        ("discount", Decimal(-3)),
        ("cancellation", Decimal(-5)),    # Pedido anulado: manda el estado.
        ("return", Decimal(-10)),
        ("shipping", Decimal(-5)),        # Un envío devuelto sigue siendo envío.
        ("return", Decimal(-10)),
        ("return", Decimal(-9)),
    ]
    assert [line.country_code for line in result.lines][:3] == ["IE", "ES", None]
    # Mismo pedido y referencia que la fila anterior, aunque cambien la fecha y el precio.
    assert [i.row for i in result.issues if i.code == "possible_duplicate"] == [9]


@pytest.mark.parametrize("code", ["es", "ESP", ""])
def test_a_country_code_that_is_not_two_capital_letters_is_rejected(code):
    with pytest.raises(ValidationError, match="dos letras"):
        ImportProfile.model_validate(DEFINITION | {"country_codes": {"España": code}})
