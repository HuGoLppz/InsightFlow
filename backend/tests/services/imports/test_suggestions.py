"""Columnas sugeridas para cada campo interno, según su nombre (D39).

Solo son sugerencias: el usuario las revisa. Ante la duda no se sugiere nada.
"""

from app.services.imports.profiles import load_builtin_profile
from app.services.imports.suggestions import suggest_columns


def test_the_tpv_columns_are_suggested_as_its_profile_maps_them():
    tpv = load_builtin_profile("tpv_tienda")
    columns = ["Id línea", "Ticket", "Fecha", "Hora", "Código", "Artículo", "Unidades", "PVP",
               "Descuento", "IVA %", "Estado", "Cliente", "País"]

    assert suggest_columns(columns) == tpv.columns


def test_the_online_retail_columns_are_suggested_as_its_profile_maps_them():
    retail = load_builtin_profile("online_retail")
    columns = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice",
               "CustomerID", "Country"]

    assert suggest_columns(columns) == retail.columns


def test_case_accents_spaces_and_punctuation_do_not_matter():
    assert suggest_columns(["  FECHA ", "Pais", "precio_unitario", "Nº factura"]) == {
        "transaction_date": "  FECHA ", "country": "Pais", "unit_price": "precio_unitario",
        "document_id": "Nº factura"}


def test_a_field_two_columns_could_be_is_not_suggested():
    # «Fecha» y «Date» encajan las dos con la fecha: que elija el usuario.
    assert suggest_columns(["Fecha", "Date", "Importe"]) == {"amount": "Importe"}


def test_ambiguous_names_are_not_suggested():
    # «IVA» puede ser el tipo o la cuota del impuesto; «Subtotal», el importe antes o
    # después de descuentos.
    assert suggest_columns(["IVA", "Subtotal", "Observaciones"]) == {}


def test_tax_rate_and_tax_amount_are_told_apart():
    assert suggest_columns(["IVA %", "Cuota IVA"]) == {"tax_rate": "IVA %", "tax_amount": "Cuota IVA"}


def test_columns_that_are_not_text_are_ignored():
    assert suggest_columns([2024, "Importe"]) == {"amount": "Importe"}


def test_the_cost_is_suggested_by_its_usual_names():
    # D79. Si es por unidad o por línea lo pregunta el asistente: el nombre no basta.
    for name in ("Coste", "COSTO", "Cost", "Coste unitario", "Unit Cost", "Precio de coste",
                 "Coste total"):
        assert suggest_columns([name]) == {"cost_amount": name}, name
    # Los dos a la vez: que elija el usuario.
    assert suggest_columns(["Coste unitario", "Coste total"]) == {}


def test_the_supplier_the_brand_the_payment_and_the_email_are_suggested_by_their_usual_names():
    assert suggest_columns(["Proveedor", "Marca", "Forma de pago", "Correo electrónico"]) == {
        "supplier": "Proveedor", "brand": "Marca", "payment_method": "Forma de pago",
        "customer_email": "Correo electrónico"}
    # Según el programa, «Vendor» es el proveedor o la marca, y «Pago» puede ser un importe.
    assert suggest_columns(["Vendor", "Pago"]) == {}


def test_the_store_the_channel_and_the_seller_are_suggested_by_their_usual_names():
    # D80.
    assert suggest_columns(["Tienda", "Canal de venta", "Vendedor"]) == {
        "store": "Tienda", "channel": "Canal de venta", "seller": "Vendedor"}
    assert suggest_columns(["Store", "Sales Channel", "Salesperson"]) == {
        "store": "Store", "channel": "Sales Channel", "seller": "Salesperson"}
    # «Origen» puede ser el país o el canal; «Almacén», de dónde sale y no dónde se vende.
    assert suggest_columns(["Origen", "Almacén"]) == {}


def test_category_and_region_are_suggested_by_their_usual_names():
    # D55 y D56.
    assert suggest_columns(["Categoría", "Provincia"]) == {
        "product_category": "Categoría", "region": "Provincia"}
    assert suggest_columns(["Category", "Region"]) == {
        "product_category": "Category", "region": "Region"}
    # Dos niveles del mismo lugar: que elija el usuario.
    assert suggest_columns(["Provincia", "Región"]) == {}
