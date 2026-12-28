"""El motivo del descuento (D123) y el modelo, la talla y el color (D124), al importar."""

from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile
from app.services.imports.suggestions import suggest_columns


def test_they_are_suggested_by_their_usual_names():
    assert suggest_columns(["Cupón", "Modelo", "Talla", "Color"]) == {
        "discount_reason": "Cupón", "product_model": "Modelo", "product_size": "Talla",
        "product_color": "Color"}
    assert suggest_columns(["Discount Code", "Size", "Colour"]) == {
        "discount_reason": "Discount Code", "product_size": "Size", "product_color": "Colour"}
    # «Descuento» es un importe y «Motivo» puede ser el de una devolución.
    assert suggest_columns(["Descuento", "Motivo"]) == {"discount_amount": "Descuento"}


def test_each_line_keeps_them_as_they_came(tmp_path):
    path = tmp_path / "ventas.csv"
    path.write_text("Fecha,Importe,Cupón,Modelo,Talla,Color\n"
                    "2026-03-01,10, VERANO10 ,Camiseta,M,Rojo\n"
                    "2026-03-01,20,,,38,\n", encoding="utf-8")
    result = run_import(path, ImportProfile(
        name="P", timezone="Europe/Madrid", currency="EUR",
        columns={"transaction_date": "Fecha", "amount": "Importe", "discount_reason": "Cupón",
                 "product_model": "Modelo", "product_size": "Talla", "product_color": "Color"},
        classification_rules=[{"line_type": "sale", "description": "Venta"}]))

    assert [(l.discount_reason, l.product_model, l.product_size, l.product_color)
            for l in result.lines] == [("VERANO10", "Camiseta", "M", "Rojo"), (None, None, "38", None)]
    # Que falten no es una incidencia.
    assert not {i.field for i in result.issues} & {"discount_reason", "product_model", "product_color"}
