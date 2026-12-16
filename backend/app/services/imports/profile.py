"""Perfil de importación: cómo interpretar los archivos de un origen concreto.

Es un objeto de datos y no código: en la Etapa 2 se guardará en la base de
datos por empresa, y en la Etapa 4 lo creará el asistente de importación.
Por eso se valida con Pydantic, igual que cualquier dato que introduce un
usuario. Ver docs/InsightFlow.md §6.3 y docs/IMPORT_FORMAT.md §3.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.services.imports.canonical import MAPPABLE_FIELDS, LineType

_ISO_4217 = re.compile(r"[A-Z]{3}")


class ClassificationRule(BaseModel):
    """Asigna un tipo de línea cuando se cumplen todas sus condiciones.

    Las condiciones que valen None no se comprueban. Los códigos y prefijos se
    comparan sin distinguir mayúsculas y minúsculas.
    """

    model_config = ConfigDict(frozen=True)

    line_type: LineType
    description: str
    document_prefix: str | None = None
    product_refs: frozenset[str] | None = None
    product_ref_prefix: str | None = None
    zero_price: bool | None = None
    has_customer: bool | None = None
    quantity_sign: Literal["positive", "negative"] | None = None

    def matches(
        self,
        *,
        document_id: str | None,
        product_ref: str | None,
        quantity: Decimal | None,
        unit_price: Decimal | None,
        customer_ref: str | None,
    ) -> bool:
        doc = (document_id or "").upper()
        product = (product_ref or "").upper()

        if self.document_prefix is not None and not doc.startswith(self.document_prefix.upper()):
            return False
        if self.product_refs is not None and product not in {p.upper() for p in self.product_refs}:
            return False
        if self.product_ref_prefix is not None and not product.startswith(self.product_ref_prefix.upper()):
            return False
        if self.zero_price is not None and (unit_price is not None and unit_price == 0) != self.zero_price:
            return False
        if self.has_customer is not None and (customer_ref is not None) != self.has_customer:
            return False
        if self.quantity_sign == "positive" and not (quantity is not None and quantity > 0):
            return False
        if self.quantity_sign == "negative" and not (quantity is not None and quantity < 0):
            return False
        return True


class ImportProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    source_system: str | None = None

    # Campo canónico -> nombre de la columna en el archivo de origen.
    columns: dict[str, str]

    sheet_name: str | None = None          # Excel: hoja a leer. None = la primera.
    timezone: str                          # Zona de las fechas que no la indican.
    date_format: str | None = None         # strptime. None = fecha nativa o ISO 8601.
    decimal_separator: Literal[".", ","] = "."
    currency: str | None = None            # Moneda si el archivo no tiene columna.

    uppercase_product_ref: bool = False                 # D5
    document_status_prefixes: dict[str, str] = {}       # Prefijo de documento -> status.
    country_codes: dict[str, str | None] = {}           # País en origen -> ISO 3166-1.
    classification_rules: tuple[ClassificationRule, ...] = ()

    @field_validator("columns")
    @classmethod
    def _known_fields(cls, columns: dict[str, str]) -> dict[str, str]:
        unknown = sorted(set(columns) - MAPPABLE_FIELDS)
        if unknown:
            raise ValueError(f"campos canónicos desconocidos: {', '.join(unknown)}")
        return columns

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"zona horaria desconocida: {value}") from None
        return value

    @field_validator("currency")
    @classmethod
    def _iso_currency(cls, value: str | None) -> str | None:
        if value is not None and not _ISO_4217.fullmatch(value):
            raise ValueError(f"la moneda debe ser un código ISO 4217 de tres letras, como EUR: {value!r}")
        return value

    @model_validator(mode="after")
    def _minimum_information(self) -> ImportProfile:
        # docs/InsightFlow.md §6.4: hace falta una fecha y un importe, o
        # cantidad y precio unitario para calcularlo.
        if "transaction_date" not in self.columns:
            raise ValueError("el perfil debe indicar la columna de transaction_date")
        can_compute = "quantity" in self.columns and "unit_price" in self.columns
        if "amount" not in self.columns and not can_compute:
            raise ValueError("el perfil debe indicar la columna del importe, "
                             "o las de cantidad y precio unitario para calcularlo")
        if "currency" not in self.columns and self.currency is None:
            raise ValueError("el perfil debe indicar la columna de moneda o una moneda predeterminada")
        return self
