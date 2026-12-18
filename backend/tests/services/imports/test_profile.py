"""Validación de los perfiles de importación (InsightFlow.md §6.3)."""

import pytest
from pydantic import ValidationError

from app.services.imports.profile import ImportProfile, load_profile
from app.services.imports.profiles import PROFILES_DIR, builtin_profile_names, load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")


def make_profile(**overrides):
    data = {
        "name": "Perfil de prueba",
        "columns": {"transaction_date": "Fecha", "amount": "Importe"},
        "currency": "EUR",
        "timezone": "Europe/Madrid",
    }
    data.update(overrides)
    return ImportProfile(**data)


def test_online_retail_profile_is_valid():
    assert ONLINE_RETAIL.currency == "GBP"
    assert ONLINE_RETAIL.timezone == "Europe/London"


def test_minimal_profile_with_date_and_amount_is_valid():
    assert make_profile().name == "Perfil de prueba"


def test_amount_can_come_from_quantity_and_unit_price():
    profile = make_profile(columns={"transaction_date": "Fecha", "quantity": "Uds", "unit_price": "Precio"})
    assert "amount" not in profile.columns


def test_unknown_timezone_is_rejected():
    with pytest.raises(ValidationError, match="zona horaria"):
        make_profile(timezone="Europe/Atlantis")


def test_profile_without_date_column_is_rejected():
    with pytest.raises(ValidationError, match="transaction_date"):
        make_profile(columns={"amount": "Importe"})


def test_profile_without_any_way_to_get_the_amount_is_rejected():
    with pytest.raises(ValidationError, match="importe"):
        make_profile(columns={"transaction_date": "Fecha", "quantity": "Uds"})


def test_profile_without_currency_column_or_default_is_rejected():
    with pytest.raises(ValidationError, match="moneda"):
        make_profile(currency=None)


def test_currency_must_be_an_iso_code():
    with pytest.raises(ValidationError, match="ISO 4217"):
        make_profile(currency="euros")


def test_unknown_canonical_field_is_rejected():
    with pytest.raises(ValidationError, match="precio_total"):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "precio_total": "X"})


# --- Opciones añadidas para otros orígenes -------------------------------

def test_status_column_requires_translating_its_values():
    with pytest.raises(ValidationError, match="estado"):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "status": "Estado"})


def test_status_values_that_only_differ_in_case_are_rejected():
    with pytest.raises(ValidationError, match="mayúsculas"):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "status": "Estado"},
                     status_values={"Anulado": "cancelled", "ANULADO": "cancelled"})


def test_status_values_must_use_the_canonical_vocabulary():
    with pytest.raises(ValidationError):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "status": "Estado"},
                     status_values={"Anulado": "borrado"})


def test_tax_included_needs_a_way_to_remove_the_tax():
    with pytest.raises(ValidationError, match="impuestos"):
        make_profile(tax_mode="included")


def test_tax_included_with_a_default_rate_is_valid():
    assert make_profile(tax_mode="included", default_tax_rate="21").default_tax_rate == 21


def test_tax_included_with_a_tax_rate_column_is_valid():
    profile = make_profile(tax_mode="included",
                           columns={"transaction_date": "Fecha", "amount": "Importe", "tax_rate": "IVA"})
    assert profile.tax_mode == "included"


def test_tax_rate_must_be_a_percentage():
    with pytest.raises(ValidationError, match="porcentaje"):
        make_profile(tax_mode="included", default_tax_rate="121")


def test_discount_column_requires_saying_whether_it_is_already_applied():
    with pytest.raises(ValidationError, match="descuento"):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "discount_amount": "Dto"})


def test_decimal_and_thousands_separators_must_differ():
    with pytest.raises(ValidationError, match="separador"):
        make_profile(decimal_separator=",", thousands_separator=",")


def test_unknown_encoding_is_rejected():
    with pytest.raises(ValidationError, match="codificación"):
        make_profile(encoding="klingon-8")


def test_duplicate_key_must_use_mapped_fields():
    with pytest.raises(ValidationError, match="duplicate_key"):
        make_profile(duplicate_key=("transaction_date", "document_id"))


# --- Perfiles como datos (carencia 9) ------------------------------------

def test_profile_survives_a_json_round_trip():
    assert ImportProfile.model_validate_json(ONLINE_RETAIL.model_dump_json()) == ONLINE_RETAIL


def test_builtin_profiles_are_listed():
    assert {"online_retail", "tpv_tienda"} <= set(builtin_profile_names())


def test_builtin_profile_is_loaded_from_its_json_file():
    assert load_builtin_profile("online_retail") == load_profile(PROFILES_DIR / "online_retail.json")


def test_profile_is_loaded_from_any_json_path(tmp_path):
    path = tmp_path / "mi_perfil.json"
    path.write_text(make_profile().model_dump_json(), encoding="utf-8")
    assert load_profile(path).name == "Perfil de prueba"


def test_invalid_json_profile_explains_the_problem(tmp_path):
    path = tmp_path / "roto.json"
    path.write_text('{"name": "Roto", "columns": {"amount": "Importe"}, '
                    '"timezone": "Europe/Madrid", "currency": "EUR"}', encoding="utf-8")
    with pytest.raises(ValidationError, match="transaction_date"):
        load_profile(path)


def test_tax_columns_require_saying_whether_amounts_include_tax():
    with pytest.raises(ValidationError, match="tax_mode"):
        make_profile(columns={"transaction_date": "Fecha", "amount": "Importe", "tax_amount": "IVA"})


def test_sets_are_serialized_in_a_stable_order():
    # Un perfil guardado y vuelto a leer debe dar el mismo JSON: antes, el orden
    # de product_refs dependía de la semilla de hash de Python y del historial del conjunto.
    from app.services.imports.profile import ClassificationRule

    forward = ClassificationRule(line_type="other", description="x",
                                 product_refs=["POST", "DOT", "M", "C2"])
    backward = ClassificationRule(line_type="other", description="x",
                                  product_refs=["C2", "M", "DOT", "POST"])

    assert forward.model_dump(mode="json")["product_refs"] == ["C2", "DOT", "M", "POST"]
    assert backward.model_dump(mode="json") == forward.model_dump(mode="json")


@pytest.mark.parametrize("name", builtin_profile_names())
def test_builtin_rule_descriptions_read_well_in_the_warnings(name):
    # Una línea «Otras» enseña la descripción de su regla: sin referencias internas como «(D8)».
    descriptions = [rule.description for rule in load_builtin_profile(name).classification_rules]
    assert [d for d in descriptions if "(" in d or ")" in d] == []
