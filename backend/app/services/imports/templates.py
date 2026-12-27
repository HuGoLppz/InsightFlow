"""Las plantillas de importación: cómo se ajustan a un archivo y qué se cuenta de cada una (D97).

Una plantilla es un perfil incluido (profiles/*.json). Las de Shopify, WooCommerce y
PrestaShop se ajustan además al archivo que se sube: qué columnas opcionales trae, cómo
está escrito (codificación, separador, decimales, fechas) y lo que no se puede saber y
hay que preguntar. Nada ambiguo se adivina (InsightFlow.md §6.2).

Se han hecho con la documentación oficial y el código de cada programa, no con archivos
reales: por eso la importación se revisa antes de confirmarla, como todas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from app.i18n import N_
from app.services.imports.parsing import ParseError, parse_local_datetime
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import builtin_profile_names, load_builtin_profile
from app.services.imports.source import ReadOptions, SourceFormatError, open_table


@dataclass(frozen=True)
class Guide:
    """Lo que la pantalla cuenta de una plantilla antes de elegirla."""

    steps: tuple[str, ...]              # Cómo sacar el archivo del programa.
    missing: tuple[str, ...] = ()       # Lo que no habrá con ese archivo.
    untested: bool = False              # Sin probar con un archivo real.


@dataclass(frozen=True)
class _Shop:
    """Cómo reconocer el archivo de un programa de tienda."""

    required: tuple[str, ...]                       # Campos sin los que no encaja.
    alternatives: dict[str, tuple[str, ...]] = field(default_factory=dict)   # Otros nombres.
    signature: tuple[str, ...] = ()                 # Una de estas columnas tiene que estar.


_SHOPS = {
    "shopify": _Shop(
        required=("document_id", "transaction_date", "status", "quantity", "unit_price"),
        alternatives={"country": ("Billing Country",), "region": ("Shipping Province",)}),   # i18n: no
    "woocommerce": _Shop(
        required=("document_id", "transaction_date", "status", "quantity", "amount")),
    # Las cabeceras salen en el idioma del panel; los nombres en español no están comprobados.
    "prestashop": _Shop(
        required=("document_id", "transaction_date", "status", "amount"),
        alternatives={"transaction_date": ("Fecha",), "status": ("Estado",),    # i18n: no (cabeceras)
                      "customer_ref": ("Cliente",), "country": ("Entrega",),     # i18n: no
                      "payment_method": ("Pago",)},                              # i18n: no
        signature=("Reference", "Referencia")),                                 # i18n: no
}

_BY_NAME = N_("Los clientes se distinguen por su nombre: dos personas que se llamen igual "
            "contarán como una")

GUIDES: dict[str, Guide] = {
    "shopify": Guide(
        steps=(N_("En el panel de Shopify, entra en «Pedidos»."),
               N_("Pulsa «Exportar», elige las fechas y el formato CSV."),
               N_("Sube aquí el archivo que descargues.")),
        missing=(N_("Márgenes: el archivo no trae el coste"),
                 N_("Análisis por categoría de producto"),
                 N_("Sin la columna «Email», no habrá análisis de clientes")),
        untested=True),
    "woocommerce": Guide(
        steps=(N_("En WordPress, entra en «Analytics» > «Pedidos»."),
               N_("Elige las fechas."),
               N_("Pulsa «Descargar» y sube aquí el archivo.")),
        missing=(N_("Análisis de productos: no trae el detalle de los artículos"),
                 N_("Análisis por país, tienda o vendedor"), N_("Márgenes"), _BY_NAME),
        untested=True),
    "prestashop": Guide(
        steps=(N_("En el panel de PrestaShop, entra en «Pedidos»."),
               N_("Filtra las fechas y exporta la lista."),
               N_("Sube aquí el archivo. Te preguntaremos qué IVA quitar al total.")),
        missing=(N_("Análisis de productos y unidades: no trae el detalle de los artículos"),
                 N_("Márgenes"), N_("Separar los envíos: van dentro del total"), _BY_NAME),
        untested=True),
    "online_retail": Guide(steps=(
        N_("Descarga el conjunto de datos «Online Retail» de la web de UCI."),
        N_("Sube aquí su archivo Excel."))),
    "tpv_tienda": Guide(steps=(
        N_("Es un ejemplo con datos inventados, para probar la aplicación."),)),
}


@dataclass
class Questions:
    """Lo que el archivo no dice y elige el usuario antes de crear el perfil."""

    currency: bool = False
    tax_rate: bool = False
    decimal_separator: bool = False
    date_formats: list[str] = field(default_factory=list)   # "" = ISO 8601.
    statuses: list[str] = field(default_factory=list)       # Estados que la plantilla no conoce.


@dataclass
class TemplateFit:
    key: str
    missing_columns: list[str]
    definition: ImportProfile           # Ajustada al archivo, si encaja.
    questions: Questions = field(default_factory=Questions)

    @property
    def fits(self) -> bool:
        return not self.missing_columns


def fit_templates(path: Path, columns: list[str], rows: list[list[str | None]],
                  reading: ReadOptions) -> list[TemplateFit]:
    """Cada plantilla comparada con el archivo leído como `columns` y `rows`."""
    return [_fit_shop(key, load_builtin_profile(key), columns, rows, reading) if key in _SHOPS
            else _fit_own_reading(key, load_builtin_profile(key), path)
            for key in builtin_profile_names()]


def _fit_own_reading(key: str, profile: ImportProfile, path: Path) -> TemplateFit:
    """Una plantilla que ya dice cómo leer su archivo: encaja si así salen sus columnas."""
    try:
        with open_table(path, ReadOptions.of(profile)) as source:
            found = source.columns
    except SourceFormatError:
        found = []
    missing = [column for column in profile.columns.values() if column not in found]
    return TemplateFit(key, missing, profile)


def _fit_shop(key: str, profile: ImportProfile, columns: list[str],
              rows: list[list[str | None]], reading: ReadOptions) -> TemplateFit:
    shop = _SHOPS[key]
    mapped: dict[str, str] = {}
    missing = []
    for name, column in profile.columns.items():
        found = next((c for c in (column, *shop.alternatives.get(name, ())) if c in columns), None)
        if found is not None:
            mapped[name] = found
        elif name in shop.required:
            missing.append(column)
    if shop.signature and not set(shop.signature) & set(columns):
        missing.append(shop.signature[0])
    if missing:
        return TemplateFit(key, missing, profile)

    def values(*names: str) -> list[str]:
        positions = [columns.index(mapped[n]) for n in names if n in mapped]
        return [row[p].strip() for row in rows for p in positions if p < len(row) and row[p]]

    changes: dict = {"columns": mapped, "encoding": reading.encoding,
                     "csv_delimiter": reading.csv_delimiter, "skip_rows": reading.skip_rows,
                     "sheet_name": reading.sheet_name}
    questions = Questions(
        currency="currency" not in mapped,
        tax_rate=profile.tax_mode == "included")

    decimal = _decimal_separator(values("amount", "unit_price", "discount_amount",
                                        "order_discount", "order_shipping", "order_refund"))
    if decimal is None:
        questions.decimal_separator = True
    else:
        changes["decimal_separator"] = decimal
        changes["thousands_separator"] = "." if decimal == "," else ","

    formats = _date_formats(values("transaction_date"))
    if len(formats) == 1:
        changes["date_format"] = formats[0] or None
    else:
        questions.date_formats = formats

    known = {status.strip().casefold() for status in profile.status_values}
    questions.statuses = sorted({v for v in values("status") if v.casefold() not in known})

    definition = ImportProfile.model_validate({**profile.model_dump(mode="json"), **changes})
    return TemplateFit(key, [], definition, questions)


def _decimal_separator(values: list[str]) -> str | None:
    """«.» o «,», según cómo estén escritos los importes; None si no se puede saber."""
    found: set[str] = set()
    doubtful = False
    for value in values:
        last = re.search(r"([.,])(\d+)\D*$", value)
        if last is None:
            continue
        separator, digits = last.groups()
        other = "." if separator == "," else ","
        if len(digits) != 3 or other in value:
            found.add(separator)
        else:
            doubtful = True     # «1.234»: miles o tres decimales.
    if len(found) == 1:
        return found.pop()
    return None if found or doubtful else "."


_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M %z",
    "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M",
    "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y %H:%M:%S", "%m-%d-%Y %H:%M:%S", "%d-%m-%Y", "%m-%d-%Y",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y")


def _date_formats(values: list[str]) -> list[str]:
    """Los formatos con los que se leen todas las fechas; "" es ISO 8601. Con ninguno,
    todos, para que lo elija el usuario."""
    def reads(date_format: str | None) -> bool:
        try:
            for value in values:
                parse_local_datetime(value, date_format)
        except ParseError:
            return False
        return True

    if reads(None):
        return [""]
    return [f for f in _DATE_FORMATS if reads(f)] or ["", *_DATE_FORMATS]
