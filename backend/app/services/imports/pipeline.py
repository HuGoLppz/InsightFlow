"""Pipeline de importación: archivo de origen -> modelo canónico + informe.

    leer archivo -> comprobar columnas -> identificadores de línea repetidos
                 -> por cada fila: interpretar, validar, clasificar y calcular el importe
                 -> marcar posibles duplicados -> resumen de la carga

No guarda nada: la persistencia llega en la Etapa 2. Reglas en
docs/IMPORT_FORMAT.md §2 y §3.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from app.services.imports.canonical import CanonicalLine, LineStatus, LineType
from app.services.imports.classification import find_rule
from app.services.imports.countries import lookup_country
from app.services.imports.issues import Issue, Level
from app.services.imports.parsing import (
    ParseError,
    combine_date_and_time,
    is_missing,
    parse_decimal,
    parse_identifier,
    parse_local_datetime,
    parse_text,
    parse_time,
    to_utc,
)
from app.services.imports.profile import ImportProfile

_ISO_4217 = re.compile(r"[A-Z]{3}")
_FOUR_DECIMALS = Decimal("0.0001")   # D7


class SourceFormatError(Exception):
    """El archivo no se puede procesar: formato, codificación, hoja o columnas."""


@dataclass
class ImportSummary:
    file_name: str
    file_sha256: str
    rows_read: int = 0
    rows_imported: int = 0
    rows_with_errors: int = 0
    rows_with_warnings: int = 0
    rows_discarded: int = 0             # rows_empty + rows_duplicate_line_id
    rows_empty: int = 0
    rows_duplicate_line_id: int = 0     # Copias exactas con el mismo identificador de línea (D13).
    line_type_counts: dict[LineType, int] = field(default_factory=dict)
    amount_by_line_type: dict[LineType, Decimal] = field(default_factory=dict)
    lines_without_customer: int = 0
    lines_with_forced_sign: int = 0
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
    sign_forced: bool = False


@dataclass(frozen=True)
class _Context:
    """Lo que se calcula una vez por importación y necesita cada fila."""

    profile: ImportProfile
    tz: ZoneInfo
    status_lookup: dict[str, LineStatus]

    @classmethod
    def for_profile(cls, profile: ImportProfile) -> _Context:
        lookup = {key.strip().casefold(): value for key, value in profile.status_values.items()}
        return cls(profile, ZoneInfo(profile.timezone), lookup)


# --------------------------------------------------------------------------
# Lectura del archivo
# --------------------------------------------------------------------------

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(path: Path, profile: ImportProfile, sheet_name: str | None = None) -> pd.DataFrame:
    """Lee el archivo sin convertir tipos: los convierte el pipeline, fila a fila.

    CSV: todo como texto. Excel: los valores nativos de cada celda (número,
    texto, fecha), para no perder información antes de validar.
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        # utf-8-sig acepta también la marca BOM que añaden Excel y otros programas.
        encoding = "utf-8-sig" if profile.encoding.lower().replace("_", "-") in ("utf-8", "utf8") else profile.encoding
        try:
            return pd.read_csv(path, sep=profile.csv_delimiter, dtype=str, keep_default_na=False,
                               encoding=encoding, skiprows=profile.skip_rows)
        except UnicodeDecodeError:
            raise SourceFormatError(
                f"el archivo no está en la codificación «{profile.encoding}» que indica el perfil. "
                "Los archivos exportados por programas de Windows en español suelen estar en «cp1252»"
            ) from None
    if suffix == ".xlsx":
        sheet = sheet_name if sheet_name is not None else (profile.sheet_name or 0)
        try:
            return pd.read_excel(path, sheet_name=sheet, dtype=object, skiprows=profile.skip_rows)
        except ValueError as exc:
            raise SourceFormatError(f"no se puede leer la hoja «{sheet}»: {exc}") from None
    raise SourceFormatError(f"formato no admitido: «{suffix}». Se admiten .csv y .xlsx")


def _check_columns(frame: pd.DataFrame, profile: ImportProfile) -> None:
    missing = [col for col in profile.columns.values() if col not in frame.columns]
    if missing:
        found = ", ".join(map(str, frame.columns))
        hint = ""
        if len(frame.columns) == 1:
            hint = " Solo se ha encontrado una columna: revisa el separador (csv_delimiter) del perfil."
        raise SourceFormatError(f"faltan columnas en el archivo: {', '.join(missing)}. "
                                f"Columnas encontradas: {found}.{hint}")


# --------------------------------------------------------------------------
# Una fila
# --------------------------------------------------------------------------

def _signed_like(value: Decimal, reference: Decimal) -> Decimal:
    """`value` en valor absoluto, con el signo de `reference`."""
    return -abs(value) if reference < 0 else abs(value)


def transform_row(values: dict[str, object], row: int, ctx: _Context) -> _RowOutcome:
    """Convierte una fila de origen (campo canónico -> valor bruto) en una línea canónica."""
    profile = ctx.profile
    errors: list[Issue] = []
    warnings: list[Issue] = []

    def read(name: str, parser: Callable, *args):
        if name not in values:
            return None
        return attempt(name, parser, values[name], *args)

    def attempt(name: str, function: Callable, *args):
        try:
            return function(*args)
        except ParseError as exc:
            errors.append(Issue(Level.ERROR, "invalid_value", str(exc), row, name))
            return None

    def failed(*names: str) -> bool:
        return any(e.field in names for e in errors)

    def error(code: str, name: str, message: str) -> None:
        errors.append(Issue(Level.ERROR, code, message, row, name))

    def warn(code: str, name: str | None, message: str) -> None:
        warnings.append(Issue(Level.WARNING, code, message, row, name))

    # 1. Interpretar cada valor -------------------------------------------
    dec, thousands = profile.decimal_separator, profile.thousands_separator
    local_date = read("transaction_date", parse_local_datetime, profile.date_format, profile.numeric_dates)
    local_time = read("transaction_time", parse_time, profile.time_format, profile.numeric_dates)
    document_id = read("document_id", parse_identifier)
    external_line_id = read("external_line_id", parse_identifier)
    customer_ref = read("customer_ref", parse_identifier)
    product_ref = read("product_ref", parse_identifier)
    product_name = read("product_name", parse_text)
    country_label = read("country", parse_text)
    status_label = read("status", parse_text)
    quantity = read("quantity", parse_decimal, dec, thousands)
    unit_price = read("unit_price", parse_decimal, dec, thousands)
    amount = read("amount", parse_decimal, dec, thousands)
    discount_value = read("discount_amount", parse_decimal, dec, thousands)
    tax_value = read("tax_amount", parse_decimal, dec, thousands)
    tax_rate = read("tax_rate", parse_decimal, dec, thousands)
    currency_value = read("currency", parse_text)

    # 2. Fecha y hora (§2.2) ------------------------------------------------
    transaction_date = None
    if local_date is None:
        if not failed("transaction_date"):
            error("missing_value", "transaction_date", "falta la fecha de la operación")
    elif not failed("transaction_time"):
        if "transaction_time" in values:
            if local_time is None:
                warn("missing_time", "transaction_time", "falta la hora: se toma la fecha a las 00:00")
            else:
                local_date = attempt("transaction_time", combine_date_and_time, local_date, local_time)
        if local_date is not None:
            transaction_date = attempt("transaction_date", to_utc, local_date, ctx.tz)

    # 3. Estado (D12) -----------------------------------------------------
    status = None
    if status_label is not None:
        status = ctx.status_lookup.get(status_label.casefold())
        if status is None:
            error("unknown_status", "status",
                  f"el estado «{status_label}» no está en el perfil; añádelo a status_values")
    elif document_id:
        for prefix, prefix_status in profile.document_status_prefixes.items():
            if document_id.upper().startswith(prefix.upper()):
                status = prefix_status
                break

    # 4. Importe de origen (§2.3) -----------------------------------------
    if amount is None and not failed("amount"):
        if quantity is not None and unit_price is not None:
            amount = quantity * unit_price
        elif not failed("quantity", "unit_price"):
            error("missing_value", "amount",
                  "no se puede calcular el importe: falta la cantidad o el precio unitario")

    currency = currency_value.upper() if currency_value else profile.currency
    if currency is None:
        error("missing_value", "currency", "falta la moneda y el perfil no indica una predeterminada")
    elif not _ISO_4217.fullmatch(currency):
        error("invalid_value", "currency", f"«{currency}» no es un código de moneda ISO 4217")

    if errors:
        return _RowOutcome(None, errors)

    # 5. Normalizar y clasificar ------------------------------------------
    uppercased_from = None
    if profile.uppercase_product_ref and product_ref and product_ref != product_ref.upper():
        uppercased_from = product_ref
        product_ref = product_ref.upper()

    rule = find_rule(profile.classification_rules, document_id=document_id, product_ref=product_ref,
                     quantity=quantity, unit_price=unit_price, customer_ref=customer_ref,
                     status=status, amount=amount)
    if rule is None:
        line_type = LineType.OTHER
        warn("unclassified_line", "line_type",
             "la línea no encaja en ninguna regla de clasificación del perfil; se importa como «other»")
    else:
        line_type = rule.line_type
        if line_type == LineType.OTHER:
            warn("other_line_type", "line_type", f"línea clasificada como «other»: {rule.description}")

    # 6. Signo forzado por la regla (carencia 1) ----------------------------
    sign_forced = False
    if rule is not None and rule.force_sign is not None:
        target = Decimal(-1) if rule.force_sign == "negative" else Decimal(1)
        new_amount = abs(amount) * target
        new_quantity = abs(quantity) * target if quantity is not None else None
        sign_forced = new_amount != amount or new_quantity != quantity
        amount, quantity = new_amount, new_quantity

    # 7. Descuento: amount queda después del descuento (D11) -----------------
    discount_amount = None
    if discount_value is not None:
        discount_amount = abs(discount_value)
        if profile.discount_basis == "unit":
            if quantity is None:
                error("missing_value", "discount_amount",
                      "el descuento es por unidad, pero la línea no tiene cantidad")
            else:
                discount_amount *= abs(quantity)
        if not failed("discount_amount") and not profile.discount_applied:
            if discount_amount > abs(amount):
                error("invalid_value", "discount_amount",
                      f"el descuento ({discount_amount}) supera el importe de la línea ({abs(amount)})")
            else:
                amount -= _signed_like(discount_amount, amount)

    # 8. Impuestos: amount queda sin impuestos (D10) ------------------------
    tax_amount = None
    if not errors:
        rate = tax_rate if tax_rate is not None else profile.default_tax_rate
        if rate is not None and not (0 <= rate < 100):
            error("invalid_value", "tax_rate", f"el tipo de impuesto {rate} no es un porcentaje entre 0 y 100")
        elif profile.tax_mode == "included":
            if tax_value is not None:
                tax_amount = _signed_like(tax_value, amount)
                if abs(tax_amount) > abs(amount):
                    error("invalid_value", "tax_amount",
                          f"el impuesto ({abs(tax_amount)}) supera el importe de la línea ({abs(amount)})")
                else:
                    amount -= tax_amount
            elif rate is not None:
                net = (amount / (1 + rate / 100)).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
                tax_amount, amount = amount - net, net
            else:
                error("missing_value", "tax_rate",
                      "el importe incluye impuestos, pero la línea no indica el impuesto ni su tipo")
        elif profile.tax_mode == "excluded":
            if tax_value is not None:
                tax_amount = _signed_like(tax_value, amount)
            elif rate is not None:
                tax_amount = (amount * rate / 100).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)

    if errors:
        return _RowOutcome(None, errors)
    if amount == 0:
        amount = abs(amount)   # Evita el «-0» de multiplicar una cantidad negativa por 0.

    # 9. País (carencia 6) ----------------------------------------------------
    country_code = None
    if country_label is not None:
        if country_label in profile.country_codes:
            country_code = profile.country_codes[country_label]
            if country_code is None:
                warn("country_without_code", "country", f"«{country_label}» no tiene código ISO 3166-1")
        else:
            country_code = lookup_country(country_label) if profile.use_country_catalog else None
            if country_code is None:
                warn("country_without_code", "country", f"país «{country_label}» no reconocido")

    if line_type == LineType.SALE and amount == 0:
        warn("zero_amount_sale", "amount", "venta con importe 0: posible artículo gratuito o error de precio")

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
        status_label=status_label,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
    )
    return _RowOutcome(line, warnings, uppercased_from, sign_forced)


# --------------------------------------------------------------------------
# Archivo completo
# --------------------------------------------------------------------------

def _row_key(raw: tuple) -> tuple:
    """La fila con los nulos unificados, para comparar filas entre sí."""
    return tuple(None if is_missing(v) else v for v in raw)


def _line_id_groups(frame: pd.DataFrame, profile: ImportProfile, first_row: int) -> tuple[dict, dict]:
    """Analiza los identificadores de línea repetidos antes de procesar las filas (D13).

    Devuelve:
    - copies: fila -> fila original, para copias exactas que se descartan.
    - conflicts: fila -> mensaje de error, para IDs repetidos con datos distintos.
    """
    if "external_line_id" not in profile.columns:
        return {}, {}
    position = frame.columns.get_loc(profile.columns["external_line_id"])
    groups: dict[str, list[tuple[int, tuple]]] = defaultdict(list)
    for offset, raw in enumerate(frame.itertuples(index=False, name=None)):
        try:
            line_id = parse_identifier(raw[position])
        except ParseError:
            continue   # El error se informará al procesar la fila.
        if line_id is not None:
            groups[line_id].append((first_row + offset, _row_key(raw)))

    copies: dict[int, int] = {}
    conflicts: dict[int, str] = {}
    for line_id, members in groups.items():
        if len(members) < 2:
            continue
        rows = [row for row, _ in members]
        if len({key for _, key in members}) == 1:
            copies.update({row: rows[0] for row in rows[1:]})
        else:
            listed = ", ".join(map(str, rows))
            message = f"el identificador de línea «{line_id}» aparece en las filas {listed} con datos distintos"
            conflicts.update({row: message for row in rows})
    return copies, conflicts


def run_import(path: Path | str, profile: ImportProfile, sheet_name: str | None = None) -> ImportResult:
    path = Path(path)
    frame = read_source(path, profile, sheet_name)
    _check_columns(frame, profile)

    ctx = _Context.for_profile(profile)
    fields = list(profile.columns)
    positions = [frame.columns.get_loc(profile.columns[f]) for f in fields]
    key_positions = ([frame.columns.get_loc(profile.columns[f]) for f in profile.duplicate_key]
                     if profile.duplicate_key else None)
    first_row = profile.skip_rows + 2    # Número de fila en el archivo: filas omitidas + cabecera.
    copies, conflicts = _line_id_groups(frame, profile, first_row)

    summary = ImportSummary(file_name=path.name, file_sha256=file_sha256(path))
    lines: list[CanonicalLine] = []
    issues: list[Issue] = []
    first_seen: dict[tuple, int] = {}
    uppercased: set[str] = set()

    for offset, raw in enumerate(frame.itertuples(index=False, name=None)):
        row = first_row + offset
        summary.rows_read += 1

        key = _row_key(raw)
        if all(v is None for v in key):
            summary.rows_empty += 1
            continue
        if row in copies:
            summary.rows_duplicate_line_id += 1
            issues.append(Issue(Level.INFO, "duplicate_line_id",
                                f"descartada: copia exacta de la fila {copies[row]}, "
                                "con el mismo identificador de línea", row, "external_line_id"))
            continue
        if row in conflicts:
            summary.rows_with_errors += 1
            issues.append(Issue(Level.ERROR, "conflicting_line_id", conflicts[row], row, "external_line_id"))
            continue

        values = {name: raw[pos] for name, pos in zip(fields, positions)}
        outcome = transform_row(values, row, ctx)
        issues.extend(outcome.issues)
        if outcome.line is None:
            summary.rows_with_errors += 1
            continue

        # Posibles duplicados (D4): si la línea tiene ID propio, ya se comprobó arriba.
        if outcome.line.external_line_id is None:
            duplicate_key = tuple(key[p] for p in key_positions) if key_positions else key
            duplicate_of = first_seen.setdefault(duplicate_key, row)
            if duplicate_of != row:
                summary.possible_duplicates += 1
                issues.append(Issue(Level.WARNING, "possible_duplicate",
                                    f"posible duplicado: coincide con la fila {duplicate_of}", row))
        if outcome.uppercased_from:
            uppercased.add(outcome.uppercased_from)
        if outcome.sign_forced:
            summary.lines_with_forced_sign += 1
        lines.append(outcome.line)

    summary.rows_discarded = summary.rows_empty + summary.rows_duplicate_line_id
    _fill_summary(summary, lines, issues, uppercased)
    issues.extend(_summary_notes(summary, profile))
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


def _summary_notes(summary: ImportSummary, profile: ImportProfile) -> list[Issue]:
    notes = []

    def note(code: str, message: str) -> None:
        notes.append(Issue(Level.INFO, code, message))

    if summary.rows_empty:
        note("empty_rows", f"{summary.rows_empty} filas completamente vacías descartadas")
    if summary.rows_duplicate_line_id:
        note("duplicate_line_ids", f"{summary.rows_duplicate_line_id} filas descartadas por ser copias exactas "
             "de otra con el mismo identificador de línea (D13)")
    if summary.lines_without_customer:
        note("lines_without_customer", f"{summary.lines_without_customer} líneas sin cliente: "
             "se importan, pero no participan en los análisis por cliente ni en RFM")
    if summary.lines_with_forced_sign:
        note("forced_sign", f"{summary.lines_with_forced_sign} líneas con el signo cambiado por una regla "
             "del perfil (por ejemplo, devoluciones exportadas en positivo)")
    if summary.product_refs_uppercased:
        note("product_refs_uppercased", f"{summary.product_refs_uppercased} códigos de producto "
             "pasados a mayúsculas para unificarlos (D5)")
    if summary.cancellations_without_prior_sale:
        note("cancellations_without_prior_sale", f"{summary.cancellations_without_prior_sale} "
             "cancelaciones sin una venta previa del mismo cliente y producto en el archivo; "
             "restan en su propia fecha (D3)")
    if profile.tax_mode == "unknown":
        note("tax_mode_unknown", "el perfil no indica si los importes incluyen impuestos: "
             "se guardan tal como vienen (D10)")
    return notes
