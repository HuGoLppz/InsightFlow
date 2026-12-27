"""El archivo de existencias (D102): se lee como los de ventas y da un producto por fila.

La lectura, la detección del formato y las comprobaciones de CSV y Excel son las de la
importación (imports/source.py e inspection.py). Aquí solo está qué columnas tiene un archivo
de existencias y cómo se suman sus filas.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from app.i18n import N_, msg, _
from app.services.imports import inspection
from app.services.imports.parsing import (ParseError, is_missing, parse_decimal, parse_identifier,
                                          parse_text, thousands as thousands_of)
from app.services.imports.persistence import MAX_ROWS, ImportRejected
from app.services.imports.source import ReadOptions, SourceFormatError, open_table

MAX_ISSUES = 100        # Las que se enseñan; las filas con error se cuentan todas.
MAX_NAME_LENGTH = 500
MAX_STORE_LENGTH = 200
_MAX_QUANTITY = Decimal("99999999999.999")
_MAX_COST = Decimal("99999999999999.9999")

FIELDS = {"product_ref": N_("Código de producto"), "quantity": N_("Cantidad"),
          "unit_cost": N_("Coste por unidad"), "product_name": N_("Nombre del producto"),
          "store": N_("Tienda")}
REQUIRED = ("product_ref", "quantity")

# Nombres de columna habituales, sin acentos ni mayúsculas.
# Los de en inglés y francés incluyen las cabeceras de las descargas propias (D119).
_USUAL = {
    "product_ref": ("code", "code produit", "codigo", "codigo de producto", "codigo producto", "codigo articulo", "referencia",  # i18n: no (cabeceras)
                    "ref", "sku", "articulo", "product code", "stockcode"),  # i18n: no (cabeceras)
    "quantity": ("quantite", "cantidad", "existencias", "stock", "unidades", "quantity", "stock actual"),  # i18n: no (cabeceras)
    "unit_cost": ("cost per unit", "cout", "cout unitaire", "cout par unite", "coste", "coste unitario", "coste por unidad", "precio de coste", "precio coste",  # i18n: no (cabeceras)
                  "coste medio", "unit cost", "cost"),  # i18n: no (cabeceras)
    "product_name": ("product", "product name", "produit", "nom du produit", "nombre", "producto", "descripcion", "description", "nombre del producto"),  # i18n: no (cabeceras)
    "store": ("magasin", "tienda", "almacen", "local", "store"),  # i18n: no (cabeceras)
}


@dataclass(frozen=True)
class Options:
    """Qué columna es cada cosa y cómo leer el archivo; lo que no se indica, se detecta."""
    columns: dict[str, str]
    encoding: str | None = None
    csv_delimiter: str | None = None
    skip_rows: int | None = None
    sheet_name: str | None = None
    decimal_separator: str | None = None


@dataclass(frozen=True, slots=True)
class Issue:
    row: int
    column: str
    message: str


@dataclass(slots=True)
class Item:
    product_ref: str
    store: str | None
    product_name: str | None = None
    quantity: Decimal = Decimal("0")
    # Coste por unidad de las filas que lo traen: suma de coste × peso y de pesos.
    cost: Decimal = Decimal("0")
    weight: Decimal = Decimal("0")
    last_cost: Decimal | None = None

    @property
    def unit_cost(self) -> Decimal | None:
        if self.weight:
            return (self.cost / self.weight).quantize(Decimal("0.0001"), ROUND_HALF_UP)
        return self.last_cost


@dataclass
class Parsed:
    items: dict[tuple[str, str], Item] = field(default_factory=dict)    # (clave de tienda, código)
    rows: int = 0
    rows_with_errors: int = 0
    repeated_rows: int = 0
    issues: list[Issue] = field(default_factory=list)

    @property
    def products(self) -> int:
        return len({ref for _, ref in self.items})

    @property
    def negative_products(self) -> int:
        totals: dict[str, Decimal] = {}
        for (_store, ref), item in self.items.items():
            totals[ref] = totals.get(ref, Decimal("0")) + item.quantity
        return sum(1 for total in totals.values() if total < 0)


def store_key(store: str | None) -> str:
    """La misma clave que dan los análisis de las ventas (places.text_key y group_key)."""
    return "none" if store is None else "label:" + " ".join(store.split()).lower()


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c))
                    .replace("_", " ").split()).lower()


def suggest(columns: list[str]) -> dict[str, str]:
    """Qué columna parece cada cosa, por su nombre."""
    by_name: dict[str, str] = {}
    for column in columns:
        by_name.setdefault(_plain(column), column)
    found: dict[str, str] = {}
    for name, usual in _USUAL.items():
        match = next((by_name[u] for u in usual
                      if u in by_name and by_name[u] not in found.values()), None)
        if match is not None:
            found[name] = match
    return found


def inspect(path: Path, options: Options) -> inspection.Inspection:
    return inspection.inspect_file(path, inspection.ReadingChoices(
        sheet_name=options.sheet_name, encoding=options.encoding,
        csv_delimiter=options.csv_delimiter, skip_rows=options.skip_rows))


def parse(path: Path, options: Options) -> Parsed:
    """Todo el archivo, sumado por producto y tienda. Una fila con un error no se importa."""
    missing = [_(FIELDS[name]) for name in REQUIRED if not options.columns.get(name)]
    if missing:
        raise ImportRejected(msg("indica la columna de: {fields}", fields=", ".join(missing)))
    if set(options.columns) - set(FIELDS):
        raise ImportRejected(msg("hay un campo que las existencias no tienen"))
    reading = inspect(path, options).reading
    decimal = options.decimal_separator or ("," if reading.csv_delimiter in (";", None) else ".")
    thousands = "." if decimal == "," else ","
    result = Parsed()
    read = ReadOptions(encoding=reading.encoding or "utf-8",
                       csv_delimiter=reading.csv_delimiter or ",",
                       skip_rows=reading.skip_rows, sheet_name=reading.sheet_name)
    with open_table(path, read) as source:
        columns = [str(c) for c in source.columns]
        positions = {}
        for name, column in options.columns.items():
            if not column:
                continue
            if column not in columns:
                raise SourceFormatError(msg("el archivo no tiene la columna «{column}»", column=column))
            positions[name] = columns.index(column)
        for number, raw in enumerate(source.rows, start=source.first_row):
            if all(is_missing(value) for value in raw):
                continue
            result.rows += 1
            if result.rows > MAX_ROWS:
                raise ImportRejected(msg("el archivo tiene más de {rows} filas", rows=thousands_of(MAX_ROWS)))
            _row(result, number, {name: raw[at] for name, at in positions.items()},
                 options.columns, decimal, thousands)
    if not result.items:
        raise ImportRejected(msg("el archivo no tiene ninguna fila válida: revisa las columnas "
                                 "elegidas y el formato de los números"))
    return result


def _row(result: Parsed, number: int, values: dict, columns: dict[str, str], decimal: str,
         thousands: str) -> None:
    errors: list[Issue] = []

    def read(name: str, convert):
        if name not in values:
            return None
        try:
            return convert(values[name])
        except ParseError as exc:
            errors.append(Issue(number, columns[name], str(exc)))
            return None

    def number_of(value, limit: Decimal, places: str):
        found = parse_decimal(value, decimal, thousands)
        if found is None:
            return None
        if abs(found) > limit:
            raise ParseError(msg("el número es demasiado grande"))
        return found.quantize(Decimal(places), ROUND_HALF_UP)

    def text_of(value, length: int):
        found = parse_text(value)
        if found is not None and len(found) > length:
            raise ParseError(msg("el texto tiene más de {length} caracteres", length=length))
        return found

    ref = read("product_ref", parse_identifier)
    quantity = read("quantity", lambda v: number_of(v, _MAX_QUANTITY, "0.001"))
    cost = read("unit_cost", lambda v: number_of(v, _MAX_COST, "0.0001"))
    name = read("product_name", lambda v: text_of(v, MAX_NAME_LENGTH))
    store = read("store", lambda v: text_of(v, MAX_STORE_LENGTH))
    if not errors:
        if ref is None:
            errors.append(Issue(number, columns["product_ref"], msg("falta el código del producto")))
        elif quantity is None:
            errors.append(Issue(number, columns["quantity"], msg("falta la cantidad")))
        elif cost is not None and cost < 0:
            errors.append(Issue(number, columns["unit_cost"], msg("el coste no puede ser negativo")))
    if errors:
        result.rows_with_errors += 1
        result.issues.extend(errors[:MAX_ISSUES - len(result.issues)])
        return
    key = (store_key(store), ref)
    item = result.items.get(key)
    if item is None:
        item = result.items[key] = Item(product_ref=ref, store=store)
    else:
        result.repeated_rows += 1
    item.quantity += quantity
    if abs(item.quantity) > _MAX_QUANTITY:
        raise ImportRejected(msg("la suma de las cantidades de un producto es demasiado grande"))
    item.product_name = item.product_name or name
    if cost is not None:
        weight = max(quantity, Decimal("0"))
        item.cost += cost * weight
        item.weight += weight
        item.last_cost = cost
