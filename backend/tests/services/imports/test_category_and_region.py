"""La categoría del producto y la región, opcionales, se guardan como venían (D55 y D56)."""

from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile

COLUMNS = {"transaction_date": "Fecha", "amount": "Importe"}
RULES = [{"line_type": "sale", "description": "Venta", "amount_sign": "positive"}]


def lines(tmp_path, columns):
    path = tmp_path / "ventas.csv"
    path.write_text("Fecha,Importe,Familia,Provincia\n"
                    "2026-03-01,10,  Hogar  Y Cocina ,ÁVILA\n"
                    "2026-03-02,20,,\n", encoding="utf-8")
    profile = ImportProfile(name="P", timezone="Europe/Madrid", currency="EUR",
                            columns=COLUMNS | columns, classification_rules=RULES)
    result = run_import(path, profile)
    # Que falten no es una incidencia de ninguna fila.
    assert [issue for issue in result.issues if issue.row is not None] == []
    return [(line.product_category, line.region) for line in result.lines]


def test_they_are_kept_as_they_came_without_surrounding_spaces(tmp_path):
    assert lines(tmp_path, {"product_category": "Familia", "region": "Provincia"}) == [
        ("Hogar  Y Cocina", "ÁVILA"), (None, None)]


def test_a_profile_that_does_not_read_them_leaves_them_empty(tmp_path):
    assert lines(tmp_path, {}) == [(None, None), (None, None)]
