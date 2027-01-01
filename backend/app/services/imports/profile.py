"""Perfil de importación: cómo interpretar los archivos de un origen concreto.

Es un objeto de datos y no código: se guarda como JSON (en la Etapa 2, en la
base de datos por empresa) y en la Etapa 4 lo creará el asistente de
importación. Por eso se valida con Pydantic, igual que cualquier dato que
introduce un usuario. Ver docs/InsightFlow.md §6.3 y docs/IMPORT_FORMAT.md §3.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (BaseModel, ConfigDict, Field, field_serializer, field_validator,
                      model_validator)

from app.i18n import _
from app.services.imports.canonical import (FILLABLE_FIELDS, MAPPABLE_FIELDS, ORDER_AMOUNTS,
                                            LineStatus, LineType)

_ISO_4217 = re.compile(r"[A-Z]{3}")
_ISO_3166 = re.compile(r"[A-Z]{2}")
Sign = Literal["positive", "negative"]


# El csv de Python y pandas no admiten las comillas ni los saltos de línea como separador;
# el carácter nulo no se puede guardar en PostgreSQL.
UNUSABLE_DELIMITERS = frozenset('"\r\n\0')


def is_text_encoding(name: str) -> bool:
    """Si Python conoce la codificación y sirve para leer texto. `codecs.lookup` acepta
    también transformaciones como base64 o rot13, que fallan después, al leer el archivo."""
    try:
        "a".encode(name)
    except (LookupError, ValueError):    # Desconocida, no es de texto o «undefined».
        return False
    return True


def _sign_matches(value: Decimal | None, sign: Sign) -> bool:
    if value is None:
        return False
    return value > 0 if sign == "positive" else value < 0


class ClassificationRule(BaseModel):
    """Asigna un tipo de línea cuando se cumplen todas sus condiciones.

    Las condiciones que valen None no se comprueban. Los códigos y prefijos se
    comparan sin distinguir mayúsculas y minúsculas.

    `force_sign` es una acción, no una condición: deja la cantidad y el importe
    con ese signo. Sirve para orígenes que exportan las devoluciones con
    importe positivo y las marcan solo con un estado (carencia 1).
    """

    model_config = ConfigDict(frozen=True)

    line_type: LineType
    description: str
    document_prefix: str | None = None
    product_refs: frozenset[str] | None = None
    product_ref_prefix: str | None = None
    statuses: frozenset[LineStatus] | None = None
    zero_price: bool | None = None
    has_customer: bool | None = None
    quantity_sign: Sign | None = None
    amount_sign: Sign | None = None
    force_sign: Sign | None = None

    @field_serializer("product_refs", "statuses")
    def _sorted(self, values: frozenset | None) -> list | None:
        # Un conjunto no tiene orden: se guarda ordenado para que el mismo perfil
        # dé siempre el mismo JSON, sin depender de la semilla de hash de Python.
        return None if values is None else sorted(values)

    def matches(
        self,
        *,
        document_id: str | None,
        product_ref: str | None,
        quantity: Decimal | None,
        unit_price: Decimal | None,
        customer_ref: str | None,
        status: LineStatus | None = None,
        amount: Decimal | None = None,
    ) -> bool:
        doc = (document_id or "").upper()
        product = (product_ref or "").upper()

        if self.document_prefix is not None and not doc.startswith(self.document_prefix.upper()):
            return False
        if self.product_refs is not None and product not in {p.upper() for p in self.product_refs}:
            return False
        if self.product_ref_prefix is not None and not product.startswith(self.product_ref_prefix.upper()):
            return False
        if self.statuses is not None and status not in self.statuses:
            return False
        if self.zero_price is not None and (unit_price is not None and unit_price == 0) != self.zero_price:
            return False
        if self.has_customer is not None and (customer_ref is not None) != self.has_customer:
            return False
        if self.quantity_sign is not None and not _sign_matches(quantity, self.quantity_sign):
            return False
        if self.amount_sign is not None and not _sign_matches(amount, self.amount_sign):
            return False
        return True


class ImportProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    source_system: str | None = None
    notes: str | None = None

    # Campo canónico -> nombre de la columna en el archivo de origen.
    columns: dict[str, str]

    # Lectura del archivo (carencia 4).
    sheet_name: str | None = None          # Excel: hoja a leer. None = la primera.
    encoding: str = "utf-8"                # CSV. Muchos programas en español usan "cp1252".
    csv_delimiter: str = Field(",", min_length=1, max_length=1)
    skip_rows: int = Field(0, ge=0)        # Filas antes de la cabecera (títulos, logotipos...).

    # Fechas (carencia 8).
    timezone: str                          # Zona de las fechas que no la indican.
    date_format: str | None = None         # strptime. None = fecha nativa o ISO 8601.
    time_format: str | None = None         # Columna de hora separada. None = nativa o HH:MM[:SS].
    numeric_dates: Literal["excel_serial"] | None = None

    # Números (carencia 5).
    decimal_separator: Literal[".", ","] = "."
    thousands_separator: Literal[".", ",", " ", "'"] | None = None

    # Importes (carencia 3; decisiones D10 y D11).
    currency: str | None = None            # Moneda si el archivo no tiene columna.
    tax_mode: Literal["excluded", "included", "unknown"] = "unknown"
    default_tax_rate: Decimal | None = None   # Porcentaje: 21 = 21 %.
    discount_basis: Literal["line", "unit"] = "line"
    discount_applied: bool | None = None   # ¿El importe del origen ya tiene restado el descuento?
    cost_basis: Literal["line", "unit"] | None = None      # Coste de toda la línea o por unidad (D79).

    # Interpretación.
    uppercase_product_ref: bool = False                     # D5
    status_values: dict[str, LineStatus] = {}               # Estado en origen -> estado canónico (D12).
    document_status_prefixes: dict[str, LineStatus] = {}    # Prefijo de documento -> estado.
    use_country_catalog: bool = True                        # Catálogo ISO común (carencia 6).
    country_codes: dict[str, str | None] = {}               # Equivalencias propias; tienen prioridad.
    classification_rules: tuple[ClassificationRule, ...] = ()

    # Exportaciones con una fila por artículo y los datos del pedido solo en la primera (D97):
    # en las filas seguidas del mismo pedido, estos campos vacíos toman el valor de la primera.
    fill_down: tuple[str, ...] = ()

    # Duplicados (carencia 7). None = se compara la fila completa (D4).
    duplicate_key: tuple[str, ...] | None = None

    @field_validator("columns")
    @classmethod
    def _known_fields(cls, columns: dict[str, str]) -> dict[str, str]:
        unknown = sorted(set(columns) - MAPPABLE_FIELDS)
        if unknown:
            raise ValueError(_("campos canónicos desconocidos: {fields}", fields=", ".join(unknown)))
        return columns

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(_("zona horaria desconocida: {value}", value=value)) from None
        return value

    @field_validator("encoding")
    @classmethod
    def _valid_encoding(cls, value: str) -> str:
        if not is_text_encoding(value):
            raise ValueError(_("codificación de caracteres desconocida: {value}", value=value))
        return value

    @field_validator("csv_delimiter")
    @classmethod
    def _usable_delimiter(cls, value: str) -> str:
        if value in UNUSABLE_DELIMITERS:
            raise ValueError(_("el separador no puede ser una comilla doble, un salto de línea "
                               "ni un carácter nulo"))
        return value

    @field_validator("currency")
    @classmethod
    def _iso_currency(cls, value: str | None) -> str | None:
        if value is not None and not _ISO_4217.fullmatch(value):
            raise ValueError(_("la moneda debe ser un código ISO 4217 de tres letras, como EUR: {value}",
                               value=repr(value)))
        return value

    @field_validator("default_tax_rate")
    @classmethod
    def _tax_rate_is_a_percentage(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not (0 <= value < 100):
            raise ValueError(_("el tipo de impuesto es un porcentaje entre 0 y 100: {value}", value=str(value)))
        return value

    @field_validator("country_codes")
    @classmethod
    def _iso_country_codes(cls, codes: dict[str, str | None]) -> dict[str, str | None]:
        for label, code in codes.items():
            if code is not None and not _ISO_3166.fullmatch(code):
                raise ValueError(_("el código de país de «{label}» debe tener dos letras mayúsculas, como ES: "
                                   "{code}", label=label, code=repr(code)))
        return codes

    @field_validator("status_values")
    @classmethod
    def _status_keys_differ(cls, values: dict[str, LineStatus]) -> dict[str, LineStatus]:
        seen: dict[str, str] = {}
        for key in values:
            normalized = key.strip().casefold()
            if normalized in seen:
                raise ValueError(_("los estados «{first}» y «{second}» solo se diferencian en mayúsculas o "
                                   "espacios; se comparan como iguales",
                                   first=seen[normalized], second=key))
            seen[normalized] = key
        return values

    @model_validator(mode="after")
    def _consistent(self) -> ImportProfile:
        cols = self.columns
        # docs/InsightFlow.md §6.4: hace falta una fecha y un importe, o
        # cantidad y precio unitario para calcularlo.
        if "transaction_date" not in cols:
            raise ValueError(_("el perfil debe indicar la columna de transaction_date"))
        if "amount" not in cols and not ("quantity" in cols and "unit_price" in cols):
            raise ValueError(_("el perfil debe indicar la columna del importe, "
                             "o las de cantidad y precio unitario para calcularlo"))
        if "currency" not in cols and self.currency is None:
            raise ValueError(_("el perfil debe indicar la columna de moneda o una moneda predeterminada"))
        if self.thousands_separator == self.decimal_separator:
            raise ValueError(_("el separador de miles y el decimal no pueden ser el mismo"))
        if "status" in cols and not self.status_values:
            raise ValueError(_("el perfil lee una columna de estado, pero no traduce sus valores "
                             "(status_values)"))
        if self.tax_mode == "included" and not (
                "tax_amount" in cols or "tax_rate" in cols or self.default_tax_rate is not None):
            raise ValueError(_("con importes que incluyen impuestos hace falta la columna de impuesto, "
                             "la del tipo impositivo o un tipo predeterminado (default_tax_rate)"))
        if self.tax_mode == "unknown" and ("tax_amount" in cols or "tax_rate" in cols):
            raise ValueError(_("el perfil lee impuestos: debe indicar si los importes los incluyen "
                             "(tax_mode «included» o «excluded»)"))
        if "discount_amount" in cols and self.discount_applied is None:
            raise ValueError(_("el perfil lee una columna de descuento: debe indicar si el importe "
                             "ya lo tiene restado (discount_applied)"))
        if "cost_amount" in cols and self.cost_basis is None:
            raise ValueError(_("el perfil lee una columna de coste: debe indicar si es el de toda la "
                             "línea o el de una unidad (cost_basis «line» o «unit»)"))
        if "customer_email" in cols and "customer_ref" not in cols:
            raise ValueError(_("el perfil lee el correo del cliente: debe indicar también la columna "
                             "del cliente (customer_ref), que puede ser la misma"))
        if "customer_name" in cols and "customer_ref" not in cols:
            raise ValueError(_("el perfil lee el nombre del cliente: debe indicar también la columna "
                             "del cliente (customer_ref), que puede ser la misma"))
        not_fillable = sorted(set(self.fill_down) - FILLABLE_FIELDS)
        if not_fillable:
            raise ValueError(_("fill_down solo admite datos del pedido, nunca importes ni cantidades; "
                               "no admite: {fields}", fields=", ".join(not_fillable)))
        by_order = bool(self.fill_down) or any(field in cols for field, _, _ in ORDER_AMOUNTS)
        if by_order and "document_id" not in cols:
            raise ValueError(_("para completar datos o leer importes del pedido entero, el perfil "
                             "debe indicar la columna del pedido (document_id)"))
        if self.duplicate_key is not None:
            unmapped = [f for f in self.duplicate_key if f not in cols]
            if not self.duplicate_key or unmapped:
                raise ValueError(
                    _("duplicate_key solo puede usar campos que el perfil lee del archivo; no lee: "
                      "{fields}", fields=", ".join(unmapped)) if unmapped else
                    _("duplicate_key solo puede usar campos que el perfil lee del archivo"))
        return self


def load_profile(path: Path | str) -> ImportProfile:
    """Lee y valida un perfil guardado como JSON."""
    return ImportProfile.model_validate_json(Path(path).read_text(encoding="utf-8"))
