"""Catálogo común de países ISO 3166-1 (carencia 6)."""

import pytest

from app.services.imports.countries import lookup_country


@pytest.mark.parametrize("label, code", [
    ("United Kingdom", "GB"),     # nombre en inglés
    ("Reino Unido", "GB"),        # nombre en español
    ("España", "ES"),
    ("Francia", "FR"),
    ("ES", "ES"),                 # código alfa-2
    ("ESP", "ES"),                # código alfa-3
    ("Czech Republic", "CZ"),     # nombre oficial
    ("Czechia", "CZ"),            # nombre corto
])
def test_known_names_and_codes(label, code):
    assert lookup_country(label) == code


def test_lookup_ignores_case_accents_and_extra_spaces():
    assert lookup_country("  espana ") == "ES"
    assert lookup_country("ALEMANIA") == "DE"


def test_common_abbreviations():
    assert lookup_country("UK") == "GB"
    assert lookup_country("USA") == "US"
    assert lookup_country("EE.UU.") == "US"


def test_unknown_label_returns_none():
    assert lookup_country("Atlantis") is None
