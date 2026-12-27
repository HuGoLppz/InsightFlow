"""El coste de cada línea (D79): total de la línea, sin impuestos y con el signo de la línea.

Así, margen = ventas netas − coste sale bien sumando: una devolución devuelve también su coste.
"""

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services.imports.canonical import LineType
from app.services.imports.issues import Level
from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile, load_profile

BACKEND = Path(__file__).resolve().parents[3]
CASES_CSV = BACKEND / "sample-data" / "examples" / "tienda_costes_cases.csv"
CASES_PROFILE = BACKEND / "tests" / "fixtures" / "tienda_costes_profile.json"
HEADER = "Fecha,Unidades,Importe,Coste,Tipo\n"
COLUMNS = {"transaction_date": "Fecha", "quantity": "Unidades", "amount": "Importe",
           "cost_amount": "Coste", "status": "Tipo"}
STATUSES = {"venta": "completed", "devuelto": "returned", "anulado": "cancelled"}
RULES = [
    {"line_type": "return", "description": "Devuelto", "statuses": ["returned"],
     "force_sign": "negative"},
    {"line_type": "cancellation", "description": "Anulado", "statuses": ["cancelled"]},
    {"line_type": "sale", "description": "Venta", "statuses": ["completed"]},
]


def profile(**overrides) -> ImportProfile:
    values = {"name": "P", "timezone": "Europe/Madrid", "currency": "EUR", "tax_mode": "excluded",
              "columns": COLUMNS, "cost_basis": "line", "status_values": STATUSES,
              "classification_rules": RULES}
    return ImportProfile(**values | overrides)


def imported(tmp_path, *rows: str, **overrides):
    path = tmp_path / "ventas.csv"
    path.write_text(HEADER + "".join(f"2026-03-01,{row}\n" for row in rows), encoding="utf-8")
    return run_import(path, profile(**overrides))


def costs(result) -> list[Decimal | None]:
    return [line.cost_amount for line in result.lines]


def warnings(result) -> list[tuple]:
    return [(i.row, i.code, i.field) for i in result.issues_with_level(Level.WARNING)]


# --- El perfil ------------------------------------------------------------------

def test_a_cost_column_requires_saying_whether_it_is_per_unit_or_per_line():
    with pytest.raises(ValidationError, match="cost_basis"):
        profile(cost_basis=None)


def test_a_profile_saved_before_the_cost_existed_is_still_valid():
    old = {"name": "P", "timezone": "Europe/Madrid", "currency": "EUR",
           "columns": {"transaction_date": "Fecha", "amount": "Importe"}}

    assert ImportProfile.model_validate(old).cost_basis is None


# --- Por línea o por unidad ------------------------------------------------------

def test_the_cost_per_line_is_kept_and_the_one_per_unit_is_multiplied(tmp_path):
    assert costs(imported(tmp_path, "3,30,4.50,venta")) == [Decimal("4.50")]
    # 3 unidades × 4,50.
    assert costs(imported(tmp_path, "3,30,4.50,venta", cost_basis="unit")) == [Decimal("13.50")]


def test_a_profile_that_does_not_read_the_cost_leaves_it_empty(tmp_path):
    columns = {k: v for k, v in COLUMNS.items() if k != "cost_amount"}
    result = imported(tmp_path, "3,30,4.50,venta", columns=columns, cost_basis=None)

    assert costs(result) == [None]
    assert result.summary.lines_without_cost is None        # No es que falten: no se leen.
    assert "lines_without_cost" not in [i.code for i in result.issues]


# --- El signo -------------------------------------------------------------------

@pytest.mark.parametrize("row, expected", [
    ("-1,-10,4,devuelto", "-4"),        # Devolución en negativo, con el coste en positivo.
    ("-1,-10,-4,devuelto", "-4"),       # El coste ya venía en negativo: no se le da la vuelta.
    ("1,10,4,devuelto", "-4"),          # Exportada en positivo: el perfil cambia el signo.
    ("-1,-10,4,anulado", "-4"),
    ("2,20,-8,venta", "8"),             # Un programa que exporta los costes en negativo.
    ("2,0,8,venta", "8"),               # Un regalo: no ingresa nada, pero cuesta.
    ("-2,0,8,anulado", "-8"),           # Sin importe manda el signo de la cantidad…
    (",0,8,anulado", "-8"),             # …y sin cantidad, el tipo de línea.
    (",0,8,venta", "8"),
])
def test_the_cost_has_the_sign_of_its_line(tmp_path, row, expected):
    assert costs(imported(tmp_path, row)) == [Decimal(expected)]


@pytest.mark.parametrize("cost", ["4", "-4"])
def test_buying_and_returning_leaves_no_margin(tmp_path, cost):
    result = imported(tmp_path, "1,10,4,venta", f"-1,-10,{cost},devuelto")

    assert sum(line.amount - line.cost_amount for line in result.lines) == 0


def test_the_cost_does_not_change_with_the_tax_or_the_discount_of_the_line(tmp_path):
    result = imported(tmp_path, "1,12.10,4,venta", tax_mode="included", default_tax_rate="21")

    (line,) = result.lines
    assert (line.amount, line.cost_amount) == (Decimal("10.0000"), Decimal("4"))


# --- Lo que no se puede leer: la fila se importa sin coste ------------------------

def test_a_cost_that_is_not_a_number_is_a_warning_and_not_an_error(tmp_path):
    result = imported(tmp_path, "1,10,consultar,venta")

    assert costs(result) == [None]
    assert warnings(result) == [(2, "invalid_cost", "cost_amount")]
    assert (result.summary.rows_with_errors, result.summary.rows_with_warnings) == (0, 1)
    assert "sin coste" in result.issues[0].message


def test_a_cost_per_unit_without_quantity_is_unknown(tmp_path):
    result = imported(tmp_path, ",10,4,venta", cost_basis="unit")

    assert costs(result) == [None]
    assert warnings(result) == [(2, "cost_without_quantity", "cost_amount")]


@pytest.mark.parametrize("row, basis", [("1,10,1000000000000000,venta", "line"),
                                        ("99999,10,9999999999999,venta", "unit")])
def test_a_cost_that_does_not_fit_is_unknown(tmp_path, row, basis):
    result = imported(tmp_path, row, cost_basis=basis)

    assert costs(result) == [None]
    assert warnings(result) == [(2, "invalid_cost", "cost_amount")]


def test_empty_costs_are_counted_once_for_the_whole_file(tmp_path):
    result = imported(tmp_path, "1,10,,venta", "1,20,4,venta", "-1,-10,,devuelto")

    assert costs(result) == [None, Decimal("4"), None]
    assert warnings(result) == []
    assert result.summary.lines_without_cost == 2
    (note,) = [i for i in result.issues if i.code == "lines_without_cost"]
    assert note.level is Level.INFO and note.message.startswith("2 ")


# --- El archivo de ejemplo --------------------------------------------------------

def test_the_example_file():
    result = run_import(CASES_CSV, load_profile(CASES_PROFILE))

    # 10 × 4; sin coste; −1 × 4; «consultar»; un vale no cuesta nada; 1 × 2,50; −4 ya en negativo.
    assert costs(result) == [Decimal("40"), None, Decimal("-4"), None, Decimal("0"),
                             Decimal("2.5"), Decimal("-4")]
    with_cost = [line for line in result.lines if line.cost_amount is not None]
    # Ventas netas con coste: 100 − 10 − 5 + 0 − 10 = 75. Coste: 40 − 4 + 0 + 2,50 − 4 = 34,50.
    assert sum(line.amount for line in with_cost) == Decimal("75")
    assert sum(line.cost_amount for line in with_cost) == Decimal("34.5")
    assert result.summary.lines_without_cost == 2


def test_a_discount_line_costs_nothing_unless_the_file_says_otherwise(tmp_path):
    # Si quedara «sin coste», el margen saldría más alto de lo que es: nunca restaría el vale.
    rules = [{"line_type": "discount", "description": "Vale", "statuses": ["refunded"]}, *RULES]
    statuses = STATUSES | {"vale": "refunded"}
    result = imported(tmp_path, ",-5,,vale", ",-5,1,vale", ",-5,x,vale", status_values=statuses,
                      classification_rules=rules)

    assert {line.line_type for line in result.lines} == {LineType.DISCOUNT}
    assert costs(result) == [Decimal("0"), Decimal("-1"), None]
    assert result.summary.lines_without_cost == 0
