"""Pipeline de importación: archivo de origen -> modelo canónico + informe.

    leer archivo -> comprobar columnas -> por cada fila: interpretar, validar y clasificar
                 -> marcar posibles duplicados -> resumen de la carga

No guarda nada: la persistencia llega en la Etapa 2. Reglas en
docs/IMPORT_FORMAT.md §2 y §3.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from app.services.imports.canonical import CanonicalLine, LineType
from app.services.imports.classification import find_rule
from app.services.imports.issues import Issue, Level
from app.services.imports.parsing import (
    ParseError,
    is_missing,
    parse_datetime,
    parse_decimal,
    parse_identifier,
    parse_text,
)
from app.services.imports.profile import ImportProfile

_ISO_4217 = re.compile(r"[A-Z]{3}")
_NOT_IN_MAP = object()


class SourceFormatError(Exception):
    """El archivo no se puede procesar: formato no admitido, hoja o columnas ausentes."""


@dataclass
class ImportSummary:
    file_name: str
    file_sha256: str
    rows_read: int = 0
    rows_imported: int = 0
    rows_with_errors: int = 0
    rows_with_warnings: int = 0
    rows_discarded: int = 0          # Filas completamente vacías.
    line_type_counts: dict[LineType, int] = field(default_factory=dict)
    amount_by_line_type: dict[LineType, Decimal] = field(default_factory=dict)
    lines_without_customer: int = 0
    product_refs_uppercased: int = 0    # Códigos distintos modificados (D5).
    cancellations_without_prior_sale: int = 0
    possible_duplicates: int = 0
    currencies: list[str] = field(default_factory=list)
    first_transaction: datetime | None = None
    last_transaction: datetime | None = None


@dataclass
class ImportResult:
    lines: list[CanonicalLine]
    issues: list[Issue]
    summary: ImportSummary

    def issues_with_level(self, level: Level) -> list[Issue]:
        return [issue for issue in self.issues if issue.level == level]


@dataclass
class _RowOutcome:
    line: CanonicalLine | None
    issues: list[Issue]
    uppercased_from: str | None = None


# --------------------------------------------------------------------------
# Lectura del archivo
# --------------------------------------------------------------------------

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(path: Path, sheet_name: str | None = None) -> pd.DataFrame:
    """Lee el archivo sin convertir tipos: los convierte el pipeline, fila a fila.

    CSV: todo como texto. Excel: los valores nativos de cada celda (número,
    texto, fecha), para no perder información antes de validar.
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if suffix == ".xlsx":
        try:
            return pd.read_excel(path, sheet_name=sheet_name if sheet_name is not None else 0, dtype=object)
        except ValueError as exc:
            raise SourceFormatError(f"no se puede leer la hoja «{sheet_name}»: {exc}") from None
    raise SourceFormatError(f"formato no admitido: «{suffix}». Se admiten .csv y .xlsx")


def _check_columns(frame: pd.DataFrame, profile: ImportProfile) -> None:
    missing = [col for col in profile.columns.values() if col not in frame.columns]
    if missing:
        found = ", ".join(map(str, frame.columns))
        raise SourceFormatError(f"faltan columnas en el archivo: {', '.join(missing)}. "
                                f"Columnas encontradas: {found}")


# --------------------------------------------------------------------------
# Una fila
# --------------------------------------------------------------------------

def transform_row(values: dict[str, object], row: int, profile: ImportProfile, tz: ZoneInfo) -> _RowOutcome:
    """Convierte una fila de origen (campo canónico -> valor bruto) en una línea canónica."""
    errors: list[Issue] = []

    def read(name: str, parser: Callable, *args):
        if name not in values:
            return None
        try:
            return parser(values[name], *args)
        except ParseError as exc:
            errors.append(Issue(Level.ERROR, "invalid_value", str(exc), row, name))
            return None

    def failed(name: str) -> bool:
        return any(e.field == name for e in errors)

    def missing(name: str, message: str) -> None:
        errors.append(Issue(Level.ERROR, "missing_value", message, row, name))

    sep = profile.decimal_separator
    transaction_date = read("transaction_date", parse_datetime, tz, profile.date_format)
    document_id = read("document_id", parse_identifier)
    external_line_id = read("external_line_id", parse_identifier)
    customer_ref = read("customer_ref", parse_identifier)
    product_ref = read("product_ref", parse_identifier)
    product_name = read("product_name", parse_text)
    country_label = read("country", parse_text)
    status = read("status", parse_text)
    quantity = read("quantity", parse_decimal, sep)
    unit_price = read("unit_price", parse_decimal, sep)
    amount = read("amount", parse_decimal, sep)
    discount_amount = read("discount_amount", parse_decimal, sep)
    tax_amount = read("tax_amount", parse_decimal, sep)
    currency_value = read("currency", parse_text)

    if transaction_date is None and not failed("transaction_date"):
        missing("transaction_date", "falta la fecha de la operación")

    # Importe: el del archivo o, si no hay, cantidad x precio unitario (§2.3).
    if amount is None and not failed("amount"):
        if quantity is not None and unit_price is not None:
            amount = quantity * unit_price
        elif not failed("quantity") and not failed("unit_price"):
            missing("amount", "no se puede calcular el importe: falta la cantidad o el precio unitario")
    if amount is not None and amount == 0:
        amount = abs(amount)   # Evita el «-0» de multiplicar una cantidad negativa por 0.

    currency = currency_value.upper() if currency_value else profile.currency
    if currency is None:
        missing("currency", "falta la moneda y el perfil no indica una predeterminada")
    elif not _ISO_4217.fullmatch(currency):
        errors.append(Issue(Level.ERROR, "invalid_value",
                            f"«{currency}» no es un código de moneda ISO 4217", row, "currency"))

    if errors:
        return _RowOutcome(None, errors)

    warnings: list[Issue] = []
    uppercased_from = None
    if profile.uppercase_product_ref and product_ref and product_ref != product_ref.upper():
        uppercased_from = product_ref
        product_ref = product_ref.upper()

    if status is None and document_id:
        for prefix, prefix_status in profile.document_status_prefixes.items():
            if document_id.upper().startswith(prefix.upper()):
                status = prefix_status
                break

    rule = find_rule(profile.classification_rules, document_id=document_id, product_ref=product_ref,
                     quantity=quantity, unit_price=unit_price, customer_ref=customer_ref)
    if rule is None:
        line_type = LineType.OTHER
        warnings.append(Issue(Level.WARNING, "unclassified_line",
                              "la línea no encaja en ninguna regla de clasificación del perfil; "
                              "se importa como «other»", row, "line_type"))
    else:
        line_type = rule.line_type
        if line_type == LineType.OTHER:
            warnings.append(Issue(Level.WARNING, "other_line_type",
                                  f"línea clasificada como «other»: {rule.description}", row, "line_type"))

    country_code = None
    if country_label is not None:
        mapped = profile.country_codes.get(country_label, _NOT_IN_MAP)
        if mapped is _NOT_IN_MAP:
            warnings.append(Issue(Level.WARNING, "country_without_code",
                                  f"país «{country_label}» no reconocido", row, "country"))
        elif mapped is None:
            warnings.append(Issue(Level.WARNING, "country_without_code",
                                  f"«{country_label}» no tiene código ISO 3166-1", row, "country"))
        else:
            country_code = mapped

    if line_type == LineType.SALE and amount == 0:
        warnings.append(Issue(Level.WARNING, "zero_amount_sale",
                              "venta con importe 0: posible artículo gratuito o error de precio", row, "amount"))

    line = CanonicalLine(
        source_row_number=row,
        transaction_date=transaction_date,
        line_type=line_type,
        amount=amount,
        currency=currency,
        external_line_id=external_line_id,
        document_id=document_id,
        customer_ref=customer_ref,
        product_ref=product_ref,
        product_name=product_name,
        quantity=quantity,
        unit_price=unit_price,
        country_code=country_code,
        country_label=country_label,
        status=status,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
    )
    return _RowOutcome(line, warnings, uppercased_from)


# --------------------------------------------------------------------------
# Archivo completo
# --------------------------------------------------------------------------

def run_import(path: Path | str, profile: ImportProfile, sheet_name: str | None = None) -> ImportResult:
    path = Path(path)
    frame = read_source(path, sheet_name if sheet_name is not None else profile.sheet_name)
    _check_columns(frame, profile)

    tz = ZoneInfo(profile.timezone)
    fields = list(profile.columns)
    positions = [frame.columns.get_loc(profile.columns[f]) for f in fields]

    summary = ImportSummary(file_name=path.name, file_sha256=file_sha256(path))
    lines: list[CanonicalLine] = []
    issues: list[Issue] = []
    first_seen: dict[tuple, int] = {}
    uppercased: set[str] = set()

    for offset, raw in enumerate(frame.itertuples(index=False, name=None)):
        row = offset + 2   # La fila 1 es la cabecera.
        summary.rows_read += 1

        # La fila entera, con los nulos unificados, sirve para detectar copias exactas.
        key = tuple(None if is_missing(v) else v for v in raw)
        if all(v is None for v in key):
            summary.rows_discarded += 1
            continue
        duplicate_of = first_seen.setdefault(key, row)

        values = {name: raw[pos] for name, pos in zip(fields, positions)}
        outcome = transform_row(values, row, profile, tz)
        issues.extend(outcome.issues)
        if outcome.line is None:
            summary.rows_with_errors += 1
            continue

        if duplicate_of != row:
            summary.possible_duplicates += 1
            issues.append(Issue(Level.WARNING, "possible_duplicate",
                                f"posible duplicado: idéntica a la fila {duplicate_of}", row))
        if outcome.uppercased_from:
            uppercased.add(outcome.uppercased_from)
        lines.append(outcome.line)

    _fill_summary(summary, lines, issues, uppercased)
    issues.extend(_summary_notes(summary))
    return ImportResult(lines=lines, issues=issues, summary=summary)


def _fill_summary(summary: ImportSummary, lines: list[CanonicalLine],
                  issues: list[Issue], uppercased: set[str]) -> None:
    summary.rows_imported = len(lines)
    summary.rows_with_warnings = len({i.row for i in issues if i.level == Level.WARNING})
    summary.product_refs_uppercased = len(uppercased)
    summary.lines_without_customer = sum(1 for line in lines if line.customer_ref is None)

    counts = Counter(line.line_type for line in lines)
    summary.line_type_counts = {t: counts[t] for t in LineType if counts[t]}
    totals: dict[LineType, Decimal] = {}
    for line in lines:
        totals[line.line_type] = totals.get(line.line_type, Decimal(0)) + line.amount
    summary.amount_by_line_type = {t: totals[t] for t in LineType if t in totals}

    summary.currencies = sorted({line.currency for line in lines})
    if lines:
        summary.first_transaction = min(line.transaction_date for line in lines)
        summary.last_transaction = max(line.transaction_date for line in lines)
    summary.cancellations_without_prior_sale = _count_cancellations_without_prior_sale(lines)


def _count_cancellations_without_prior_sale(lines: list[CanonicalLine]) -> int:
    """Cancelaciones con cliente sin una venta anterior del mismo cliente y producto (D3)."""
    first_sale: dict[tuple[str, str | None], datetime] = {}
    for line in lines:
        if line.line_type == LineType.SALE and line.customer_ref is not None:
            key = (line.customer_ref, line.product_ref)
            if key not in first_sale or line.transaction_date < first_sale[key]:
                first_sale[key] = line.transaction_date

    unmatched = 0
    for line in lines:
        if line.line_type == LineType.CANCELLATION and line.customer_ref is not None:
            sale_date = first_sale.get((line.customer_ref, line.product_ref))
            if sale_date is None or sale_date > line.transaction_date:
                unmatched += 1
    return unmatched


def _summary_notes(summary: ImportSummary) -> list[Issue]:
    notes = []

    def note(code: str, message: str) -> None:
        notes.append(Issue(Level.INFO, code, message))

    if summary.rows_discarded:
        note("empty_rows", f"{summary.rows_discarded} filas completamente vacías descartadas")
    if summary.lines_without_customer:
        note("lines_without_customer", f"{summary.lines_without_customer} líneas sin cliente: "
             "se importan, pero no participan en los análisis por cliente ni en RFM")
    if summary.product_refs_uppercased:
        note("product_refs_uppercased", f"{summary.product_refs_uppercased} códigos de producto "
             "pasados a mayúsculas para unificarlos (D5)")
    if summary.cancellations_without_prior_sale:
        note("cancellations_without_prior_sale", f"{summary.cancellations_without_prior_sale} "
             "cancelaciones sin una venta previa del mismo cliente y producto en el archivo; "
             "restan en su propia fecha (D3)")
    return notes
