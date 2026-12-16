"""Validación de los perfiles de importación (InsightFlow.md §6.3)."""

import pytest
from pydantic import ValidationError

from app.services.imports.profile import ImportProfile
from app.services.imports.profiles.online_retail import ONLINE_RETAIL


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
