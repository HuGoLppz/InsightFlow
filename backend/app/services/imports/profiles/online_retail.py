"""Perfil del dataset Online Retail (UCI).

Cada valor de este archivo corresponde a una regla de docs/IMPORT_FORMAT.md §3
y a una decisión de docs/DECISIONS.md. Si se cambia algo aquí, hay que
actualizar esos documentos.
"""

from app.services.imports.canonical import LineType
from app.services.imports.profile import ClassificationRule, ImportProfile

_RULES = (
    # El orden importa: gana la primera regla que se cumple. Primero los
    # códigos especiales, porque un envío anulado sigue siendo un envío.
    ClassificationRule(line_type=LineType.FINANCIAL_ADJUSTMENT, description="Ajuste por deuda incobrable",
                       document_prefix="A"),
    ClassificationRule(line_type=LineType.SHIPPING, description="Envío o transporte",
                       product_refs=frozenset({"POST", "DOT", "C2"})),
    ClassificationRule(line_type=LineType.FEE, description="Comisión de terceros",
                       product_refs=frozenset({"AMAZONFEE", "BANK CHARGES", "CRUK"})),
    ClassificationRule(line_type=LineType.DISCOUNT, description="Descuento",
                       product_refs=frozenset({"D"})),
    ClassificationRule(line_type=LineType.FINANCIAL_ADJUSTMENT, description="Línea manual o ajuste (D8)",
                       product_refs=frozenset({"M", "B"})),
    ClassificationRule(line_type=LineType.OTHER, description="Muestras (D8)",
                       product_refs=frozenset({"S"})),
    ClassificationRule(line_type=LineType.OTHER, description="Vale regalo (D8)",
                       product_ref_prefix="gift_0001_"),
    ClassificationRule(line_type=LineType.CANCELLATION, description="Cancelación de producto (D3)",
                       document_prefix="C"),
    ClassificationRule(line_type=LineType.INVENTORY_MOVEMENT, description="Movimiento de inventario (D2)",
                       zero_price=True, has_customer=False),
    ClassificationRule(line_type=LineType.SALE, description="Venta de producto",
                       quantity_sign="positive"),
)

# Los 38 valores de Country del archivo. None: sin código ISO 3166-1 válido.
_COUNTRY_CODES: dict[str, str | None] = {
    "Australia": "AU",
    "Austria": "AT",
    "Bahrain": "BH",
    "Belgium": "BE",
    "Brazil": "BR",
    "Canada": "CA",
    "Channel Islands": None,       # Jersey (JE) y Guernsey (GG) son territorios distintos.
    "Cyprus": "CY",
    "Czech Republic": "CZ",
    "Denmark": "DK",
    "EIRE": "IE",
    "European Community": None,    # No es un país.
    "Finland": "FI",
    "France": "FR",
    "Germany": "DE",
    "Greece": "GR",
    "Hong Kong": "HK",
    "Iceland": "IS",
    "Israel": "IL",
    "Italy": "IT",
    "Japan": "JP",
    "Lebanon": "LB",
    "Lithuania": "LT",
    "Malta": "MT",
    "Netherlands": "NL",
    "Norway": "NO",
    "Poland": "PL",
    "Portugal": "PT",
    "RSA": "ZA",
    "Saudi Arabia": "SA",
    "Singapore": "SG",
    "Spain": "ES",
    "Sweden": "SE",
    "Switzerland": "CH",
    "USA": "US",
    "United Arab Emirates": "AE",
    "United Kingdom": "GB",
    "Unspecified": None,
}

ONLINE_RETAIL = ImportProfile(
    name="Online Retail (UCI)",
    source_system="UCI Machine Learning Repository, dataset 352",
    columns={
        "document_id": "InvoiceNo",
        "product_ref": "StockCode",
        "product_name": "Description",
        "quantity": "Quantity",
        "transaction_date": "InvoiceDate",
        "unit_price": "UnitPrice",
        "customer_ref": "CustomerID",
        "country": "Country",
    },
    timezone="Europe/London",                      # D6
    currency="GBP",                                # D6
    uppercase_product_ref=True,                    # D5
    document_status_prefixes={"C": "cancelled"},
    country_codes=_COUNTRY_CODES,
    classification_rules=_RULES,
)
