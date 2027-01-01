"""Pipeline de importación: archivo de origen -> modelo canónico + informe.

    leer archivo -> comprobar columnas -> identificadores de línea repetidos
                 -> por cada fila: interpretar, validar, clasificar y calcular el importe
                 -> marcar posibles duplicados -> resumen de la carga

No guarda nada. Reglas en docs/IMPORT_FORMAT.md §2 y §3.

Por bloques (etapa E, tarea E3): stream_import recorre el archivo fila a fila
(source.py) y entrega las líneas y las incidencias a un destino en bloques de
`chunk_rows`, así que la memoria no crece con el número de líneas. Solo crecen
con el archivo estructuras pequeñas: una huella de 16 bytes por fila para los
posibles duplicados, los identificadores de línea y las ventas por cliente y
producto. run_import junta los bloques en listas, para scripts y tests.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from itertools import islice
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

from app.i18n import N_, msg, msg_n
from app.services.imports.canonical import (ORDER_AMOUNTS, CanonicalLine, LineStatus,
                                            LineType)
from app.services.imports.classification import find_rule
from app.services.imports.countries import lookup_country
from app.services.imports.issues import Issue, Level
from app.services.imports.parsing import (
    ParseError,
    combine_date_and_time,
    is_missing,
    parse_decimal,
    parse_email,
    parse_identifier,
    parse_local_datetime,
    parse_text,
    parse_time,
    thousands,
    to_utc,
)
from app.services.imports.profile import ImportProfile
from app.services.imports.source import CHUNK_ROWS, SourceFormatError, open_source

_ISO_4217 = re.compile(r"[A-Z]{3}")
# Una línea `other`, con el nombre que le da la pantalla (D1: no entra en las ventas netas).
_IMPORTED_AS_OTHER = N_("se importa en «Otras», que no cuentan en las ventas")
_FOUR_DECIMALS = Decimal("0.0001")   # D7
# Lo máximo que cabe en las columnas de sales_lines: Numeric(18, 4) y Numeric(14, 3).
_MAX_MONEY = Decimal("99999999999999.9999")
_MAX_QUANTITY = Decimal("99999999999.999")
# Las que llevan mercancía: sin su coste, quedan fuera del margen (D79).
TYPES_WITH_COST = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN)
MAX_LISTED_ROWS = 5     # Filas que nombra el mensaje de un identificador repetido.


__all__ = ["CHUNK_ROWS", "ImportResult", "ImportSink", "ImportSummary", "SourceFormatError",
           "TooManyRows", "file_sha256", "run_import", "stream_import", "transform_row"]


class TooManyRows(Exception):
    """El archivo tiene más filas de las permitidas (D16)."""

    def __init__(self, rows: int, max_rows: int) -> None:
        self.rows = rows
        super().__init__(msg("el archivo tiene {rows} filas; el máximo es {max}",
                             rows=thousands(rows), max=thousands(max_rows)))


class ImportSink(Protocol):
    """Destino de los bloques de una importación."""

    def lines(self, lines: list[CanonicalLine]) -> None: ...

    def issues(self, issues: list[Issue]) -> None: ...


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
    # Importe por moneda y tipo de línea: nunca se suman monedas distintas (D24).
    amount_by_currency: dict[str, dict[LineType, Decimal]] = field(default_factory=dict)
    lines_without_customer: int = 0
    # Ventas, anulaciones y devoluciones sin coste (D79); None si el perfil no lee el coste.
    lines_without_cost: int | None = None
    lines_with_forced_sign: int = 0
    product_refs_uppercased: int = 0    # Códigos distintos modificados (D5).
    cancellations_without_prior_sale: int = 0
    possible_duplicates: int = 0
    currencies: list[str] = field(default_factory=list)
    first_transaction: datetime | None = None
    last_transaction: datetime | None = None
    # Las que se quitaron al confirmar solo las nuevas (D137): no están en los demás recuentos.
    lines_already_imported: int = 0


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
    # (prefijo en mayúsculas, estado), del más largo al más corto: vale el más largo (D64). El
    # orden del perfil no sirve: PostgreSQL no conserva el de las claves de un JSON.
    document_prefixes: list[tuple[str, LineStatus]]

    @classmethod
    def for_profile(cls, profile: ImportProfile) -> _Context:
        lookup = {key.strip().casefold(): value for key, value in profile.status_values.items()}
        prefixes = sorted(((prefix.upper(), value) for prefix, value
                           in profile.document_status_prefixes.items()),
                          key=lambda item: -len(item[0]))
        return cls(profile, ZoneInfo(profile.timezone), lookup, prefixes)


# --------------------------------------------------------------------------
# Lectura del archivo
# --------------------------------------------------------------------------

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_columns(columns: list, profile: ImportProfile) -> None:
    missing = [col for col in profile.columns.values() if col not in columns]
    if missing:
        found = ", ".join(map(str, columns))
        text = (N_("Faltan columnas en el archivo: {missing}. Columnas encontradas: {found}. Solo se "
                   "ha encontrado una columna: revisa el separador (csv_delimiter) del perfil. ¿Es un "
                   "archivo del tipo que espera el perfil «{profile}»?") if len(columns) == 1 else
                N_("Faltan columnas en el archivo: {missing}. Columnas encontradas: {found}. ¿Es un "
                   "archivo del tipo que espera el perfil «{profile}»?"))
        raise SourceFormatError(msg(text, missing=", ".join(missing), found=found,
                                    profile=profile.name))


# --------------------------------------------------------------------------
# Una fila
# --------------------------------------------------------------------------

def _signed_like(value: Decimal, reference: Decimal) -> Decimal:
    """`value` en valor absoluto, con el signo de `reference`."""
    return -abs(value) if reference < 0 else abs(value)


def _kept_rate(rate: Decimal | None) -> Decimal | None:
    """El tipo de impuesto como se guarda: con cuatro decimales, como mucho."""
    return None if rate is None else rate.quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)


def _line_cost(value: object, *, profile: ImportProfile, line_type: LineType, amount: Decimal,
               quantity: Decimal | None, warn: Callable[[str, str], None]) -> Decimal | None:
    """El coste total de una línea, con su signo (D79); None si no se sabe.

    Un coste que no se puede leer no impide importar la venta: se avisa con `warn`."""
    try:
        cost = parse_decimal(value, profile.decimal_separator, profile.thousands_separator)
    except ParseError as exc:
        warn("invalid_cost", msg("{problem}: la línea se importa sin coste", problem=str(exc)))
        return None
    if cost is None:
        # Un descuento no lleva mercancía. Sin coste, quedaría fuera del margen y no lo bajaría.
        return Decimal(0) if line_type == LineType.DISCOUNT else None
    if profile.cost_basis == "unit" and cost.copy_abs() <= _MAX_MONEY:
        if quantity is None:
            warn("cost_without_quantity", msg("el coste es por unidad y la línea no tiene cantidad: se "
                                              "importa sin coste"))
            return None
        cost *= quantity
    if cost.copy_abs() > _MAX_MONEY:
        warn("invalid_cost", msg("el coste es demasiado grande: la línea se importa sin él. ¿Es la "
                                 "columna correcta?"))
        return None
    # Como en el archivo puede venir en positivo o en negativo, manda la línea. Una sin importe
    # (un regalo) tiene el signo de su cantidad y, sin ella, el de su tipo.
    gives_back = line_type in (LineType.CANCELLATION, LineType.RETURN)
    return _signed_like(cost, amount or quantity or Decimal(-1 if gives_back else 1))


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

    def check_fits(name: str, value: Decimal | None) -> None:
        # copy_abs() no redondea ni falla con ningún exponente, y abs() sí.
        largest = _MAX_QUANTITY if name == "quantity" else _MAX_MONEY
        if value is not None and value.copy_abs() > largest:
            error("invalid_value", name, msg("el número es demasiado grande: el máximo es {max}. "
                                             "¿Es la columna correcta?", max=f"{largest:f}"))

    # 1. Interpretar cada valor -------------------------------------------
    dec, thousands = profile.decimal_separator, profile.thousands_separator
    local_date = read("transaction_date", parse_local_datetime, profile.date_format, profile.numeric_dates)
    local_time = read("transaction_time", parse_time, profile.time_format, profile.numeric_dates)
    document_id = read("document_id", parse_identifier)
    external_line_id = read("external_line_id", parse_identifier)
    customer_ref = read("customer_ref", parse_identifier)
    product_ref = read("product_ref", parse_identifier)
    product_name = read("product_name", parse_text)
    product_category = read("product_category", parse_text)
    customer_name = read("customer_name", parse_text)
    country_label = read("country", parse_text)
    region = read("region", parse_text)
    store = read("store", parse_text)
    channel = read("channel", parse_text)
    seller = read("seller", parse_text)
    supplier = read("supplier", parse_text)
    brand = read("brand", parse_text)
    payment_method = read("payment_method", parse_text)
    discount_reason = read("discount_reason", parse_text)
    product_model = read("product_model", parse_text)
    product_size = read("product_size", parse_text)
    product_color = read("product_color", parse_text)
    status_label = read("status", parse_text)
    quantity = read("quantity", parse_decimal, dec, thousands)
    unit_price = read("unit_price", parse_decimal, dec, thousands)
    amount = read("amount", parse_decimal, dec, thousands)
    discount_value = read("discount_amount", parse_decimal, dec, thousands)
    tax_value = read("tax_amount", parse_decimal, dec, thousands)
    tax_rate = read("tax_rate", parse_decimal, dec, thousands)
    currency_value = read("currency", parse_text)
    # Antes de operar con ellos: con números enormes, los cálculos también fallan.
    for name, value in (("quantity", quantity), ("unit_price", unit_price), ("amount", amount),
                        ("discount_amount", discount_value), ("tax_amount", tax_value)):
        check_fits(name, value)

    # 2. Fecha y hora (§2.2) ------------------------------------------------
    transaction_date = None
    if local_date is None:
        if not failed("transaction_date"):
            error("missing_value", "transaction_date", msg("falta la fecha de la operación"))
    elif not failed("transaction_time"):
        if "transaction_time" in values:
            if local_time is None:
                warn("missing_time", "transaction_time", msg("falta la hora: se toma la fecha a las 00:00"))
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
                  msg("el perfil no dice qué significa el estado «{status}»; si es un estado nuevo "
                      "del programa de origen, hay que añadirlo al perfil", status=status_label))
    elif document_id:
        status = next((prefix_status for prefix, prefix_status in ctx.document_prefixes
                       if document_id.upper().startswith(prefix)), None)

    # 4. Importe de origen (§2.3) -----------------------------------------
    if amount is None and not failed("amount"):
        if quantity is not None and unit_price is not None:
            if not failed("quantity", "unit_price"):
                amount = quantity * unit_price
                check_fits("amount", amount)
        elif not failed("quantity", "unit_price"):
            error("missing_value", "amount",
                  msg("no se puede calcular el importe: falta la cantidad o el precio unitario"))

    currency = currency_value.upper() if currency_value else profile.currency
    if currency is None:
        error("missing_value", "currency", msg("falta la moneda y el perfil no indica una predeterminada"))
    elif not _ISO_4217.fullmatch(currency):
        error("invalid_value", "currency", msg("«{currency}» no es un código de moneda ISO 4217", currency=currency))

    # Con fecha de anulación, el pedido está anulado diga lo que diga su estado (D97).
    if not is_missing(values.get("cancelled_at")):
        status = LineStatus.CANCELLED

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
             msg("la línea no encaja en ninguna regla del perfil: {consequence}",
                 consequence=msg(_IMPORTED_AS_OTHER)))
    else:
        line_type = rule.line_type
        if line_type == LineType.OTHER:
            warn("other_line_type", "line_type", msg("{consequence} ({rule})", consequence=msg(_IMPORTED_AS_OTHER),
                                                   rule=rule.description))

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
                      msg("el descuento es por unidad, pero la línea no tiene cantidad"))
            else:
                discount_amount *= abs(quantity)
        if not failed("discount_amount") and not profile.discount_applied:
            if discount_amount > abs(amount):
                error("invalid_value", "discount_amount",
                      msg("el descuento ({discount}) supera el importe de la línea ({amount})",
                          discount=str(discount_amount), amount=str(abs(amount))))
            else:
                amount -= _signed_like(discount_amount, amount)

    # 8. Impuestos: amount queda sin impuestos (D10) ------------------------
    tax_amount = None
    known_rate = None       # El que se guarda: del archivo o, si se ha usado, del perfil (D101).
    if not errors:
        rate = tax_rate if tax_rate is not None else profile.default_tax_rate
        if rate is not None and not (0 <= rate < 100):
            error("invalid_value", "tax_rate", msg("el tipo de impuesto {rate} no es un porcentaje entre 0 y 100",
                                             rate=str(rate)))
        elif profile.tax_mode == "included":
            if tax_value is not None:
                tax_amount = _signed_like(tax_value, amount)
                if abs(tax_amount) > abs(amount):
                    error("invalid_value", "tax_amount",
                          msg("el impuesto ({tax}) supera el importe de la línea ({amount})",
                              tax=str(abs(tax_amount)), amount=str(abs(amount))))
                else:
                    amount -= tax_amount
            elif rate is not None:
                net = (amount / (1 + rate / 100)).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
                tax_amount, amount = amount - net, net
            else:
                error("missing_value", "tax_rate",
                      msg("el importe incluye impuestos, pero la línea no indica el impuesto ni su tipo"))
        elif profile.tax_mode == "excluded":
            if tax_value is not None:
                tax_amount = _signed_like(tax_value, amount)
            elif rate is not None:
                tax_amount = (amount * rate / 100).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
        if profile.tax_mode != "unknown":
            known_rate = _kept_rate(tax_rate if tax_value is not None else rate)

    if not errors:
        check_fits("discount_amount", discount_amount)      # Por unidad, se multiplica por la cantidad.
    if errors:
        return _RowOutcome(None, errors)
    if amount == 0:
        amount = abs(amount)   # Evita el «-0» de multiplicar una cantidad negativa por 0.

    # 9. Coste (D79) ----------------------------------------------------------
    cost_amount = None
    if "cost_amount" in values:
        cost_amount = _line_cost(values["cost_amount"], profile=profile, line_type=line_type,
                                 amount=amount, quantity=quantity,
                                 warn=lambda code, message: warn(code, "cost_amount", message))

    # 10. Correo del cliente (D107) ---------------------------------------------
    customer_email = None
    if "customer_email" in values:
        try:
            customer_email = parse_email(values["customer_email"])
        except ParseError as exc:
            warn("invalid_email", "customer_email",
                 msg("{problem}: la línea se importa sin correo", problem=str(exc)))

    # 11. País (carencia 6) ---------------------------------------------------
    country_code = None
    if country_label is not None:
        if country_label in profile.country_codes:
            country_code = profile.country_codes[country_label]
            if country_code is None:
                warn("country_without_code", "country", msg("«{country}» no tiene código ISO 3166-1", country=country_label))
        else:
            country_code = lookup_country(country_label) if profile.use_country_catalog else None
            if country_code is None:
                warn("country_without_code", "country", msg("país «{country}» no reconocido", country=country_label))

    if line_type == LineType.SALE and amount == 0:
        warn("zero_amount_sale", "amount", msg("venta con importe 0: posible artículo gratuito o error de precio"))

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
        product_category=product_category,
        quantity=quantity,
        unit_price=unit_price,
        country_code=country_code,
        country_label=country_label,
        region=region,
        status=status,
        status_label=status_label,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
        cost_amount=cost_amount,
        store=store,
        channel=channel,
        seller=seller,
        supplier=supplier,
        brand=brand,
        payment_method=payment_method,
        discount_reason=discount_reason,
        product_model=product_model,
        product_size=product_size,
        product_color=product_color,
        tax_rate=known_rate,
        customer_email=customer_email,
        customer_name=customer_name,
    )
    return _RowOutcome(line, warnings, uppercased_from, sign_forced)


# --------------------------------------------------------------------------
# Importes del pedido entero (D97)
# --------------------------------------------------------------------------

# Cada aviso, entero para cada importe: (no se importa, ya era otro, no se importa con su valor).
_ORDER_AMOUNT_TEXTS = {
    "order_discount": (
        N_("el descuento del pedido no se importa: {problem}"),
        N_("el descuento del pedido ya era {first} en la fila {row}: los {value} de esta fila no se "
           "importan"),
        N_("el descuento del pedido ({value}) no se importa: {reason}")),
    "order_shipping": (
        N_("el envío del pedido no se importa: {problem}"),
        N_("el envío del pedido ya era {first} en la fila {row}: los {value} de esta fila no se "
           "importan"),
        N_("el envío del pedido ({value}) no se importa: {reason}")),
    "order_refund": (
        N_("el reembolso del pedido no se importa: {problem}"),
        N_("el reembolso del pedido ya era {first} en la fila {row}: los {value} de esta fila no se "
           "importan"),
        N_("el reembolso del pedido ({value}) no se importa: {reason}")),
}
_NOT_A_SALE = (LineStatus.PENDING, LineStatus.CANCELLED)


@dataclass
class _Order:
    """Las filas seguidas de un mismo pedido."""

    document_id: str | None
    first: dict[str, object]                # La primera fila, para completar las demás.
    amounts: dict[str, tuple[Decimal, int]] = field(default_factory=dict)   # Campo -> (valor, fila).
    added: set[str] = field(default_factory=set)
    not_counted: bool = False               # Anulado o sin pagar: sus importes no se importan.


def _shipping_given_back(order: _Order, main: CanonicalLine) -> Decimal:
    """El envío que va dentro del reembolso de un pedido devuelto entero.

    El envío no cuenta en las ventas netas: si su devolución restara de ellas, quedarían en
    negativo. En un reembolso parcial no se sabe qué parte es envío, y no se separa."""
    shipping, refund = (order.amounts.get(name, (Decimal(0), 0))[0]
                        for name in ("order_shipping", "order_refund"))
    whole = main.status == LineStatus.REFUNDED and not order.added and refund >= shipping
    return shipping if whole else Decimal(0)


def _order_line(main: CanonicalLine, name: str, value: Decimal, row_values: dict[str, object],
                ctx: _Context) -> CanonicalLine | str:
    """La línea de un importe del pedido, con los datos de la línea `main`; si no se puede
    calcular sin impuestos (D10), el motivo."""
    profile = ctx.profile
    part, line_type = next((p, t) for f, p, t in ORDER_AMOUNTS if f == name)
    amount = value if line_type == LineType.SHIPPING else -value
    tax_amount = None
    try:
        rate = parse_decimal(row_values.get("tax_rate"), profile.decimal_separator,
                             profile.thousands_separator)
    except ParseError:
        rate = None
    rate = rate if rate is not None else profile.default_tax_rate
    if profile.tax_mode == "included":
        if rate is None:
            return msg("incluye impuestos y no se sabe qué tipo quitarle")
        net = (amount / (1 + rate / 100)).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
        tax_amount, amount = amount - net, net
    elif profile.tax_mode == "unknown":
        rate = None
    elif rate is not None:
        tax_amount = (amount * rate / 100).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
    return CanonicalLine(
        source_row_number=main.source_row_number, row_part=part, line_type=line_type,
        transaction_date=main.transaction_date, amount=amount, currency=main.currency,
        tax_amount=tax_amount, document_id=main.document_id, customer_ref=main.customer_ref,
        country_code=main.country_code, country_label=main.country_label, region=main.region,
        status=main.status, status_label=main.status_label, store=main.store,
        channel=main.channel, seller=main.seller, payment_method=main.payment_method,
        discount_reason=main.discount_reason,
        tax_rate=_kept_rate(rate), customer_email=main.customer_email,
        customer_name=main.customer_name)


# --------------------------------------------------------------------------
# Archivo completo
# --------------------------------------------------------------------------

def _row_key(raw: tuple) -> tuple:
    """La fila con los nulos unificados, para comparar filas entre sí."""
    return tuple(None if is_missing(v) else v for v in raw)


def _digest(key: tuple) -> bytes:
    """Huella de 16 bytes de una fila: compara filas sin guardarlas en memoria.

    Unifica los valores que Python da por iguales aunque se escriban distinto
    (True y 1, 2.0 y 2), como hacía la comparación de tuplas.
    """
    def plain(value):
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    return hashlib.blake2b(repr(tuple(plain(v) for v in key)).encode(), digest_size=16).digest()


def _line_id_groups(rows: Iterable[tuple], position: int, first_row: int) -> tuple[dict, dict]:
    """Analiza los identificadores de línea repetidos antes de procesar las filas (D13).

    Es una primera pasada por el archivo: un ID repetido con datos distintos marca
    como error también las filas anteriores. Devuelve:
    - copies: fila -> fila original, para copias exactas que se descartan.
    - conflicts: fila -> mensaje de error, para IDs repetidos con datos distintos.
    """
    first: dict[str, tuple[int, bytes]] = {}
    repeated: dict[str, list[tuple[int, bytes]]] = {}
    for offset, raw in enumerate(rows):
        try:
            line_id = parse_identifier(raw[position])
        except ParseError:
            continue   # El error se informará al procesar la fila.
        if line_id is None:
            continue
        entry = (first_row + offset, _digest(_row_key(raw)))
        if line_id in repeated:
            repeated[line_id].append(entry)
        elif line_id in first:
            repeated[line_id] = [first.pop(line_id), entry]
        else:
            first[line_id] = entry

    copies: dict[int, int] = {}
    conflicts: dict[int, str] = {}
    for line_id, members in repeated.items():
        rows_of_id = [row for row, _ in members]
        if len({digest for _, digest in members}) == 1:
            copies.update({row: rows_of_id[0] for row in rows_of_id[1:]})
        else:
            message = msg("el identificador de línea «{line}» aparece en las filas {rows} con datos "
                          "distintos", line=line_id, rows=_listed(rows_of_id))
            conflicts.update({row: message for row in rows_of_id})
    return copies, conflicts


def _listed(rows: list[int]) -> str:
    """«2, 6, 10, 14, 18 y 995 más», con MAX_LISTED_ROWS como mucho: el texto se guarda en
    cada una de las filas, y con todas ocuparía el cuadrado de las que se repiten."""
    listed = ", ".join(map(str, rows[:MAX_LISTED_ROWS]))
    more = len(rows) - MAX_LISTED_ROWS
    return listed if more <= 0 else msg_n("{listed} y {n} más", "{listed} y {n} más", more,
                                            listed=listed)


class _Collect:
    def __init__(self) -> None:
        self.all_lines: list[CanonicalLine] = []
        self.all_issues: list[Issue] = []

    def lines(self, lines: list[CanonicalLine]) -> None:
        self.all_lines.extend(lines)

    def issues(self, issues: list[Issue]) -> None:
        self.all_issues.extend(issues)


def run_import(path: Path | str, profile: ImportProfile, sheet_name: str | None = None,
               *, chunk_rows: int = CHUNK_ROWS, stop_after: int | None = None) -> ImportResult:
    """Importa el archivo (o sus primeras `stop_after` filas) y devuelve todas sus
    líneas e incidencias en memoria."""
    sink = _Collect()
    summary = stream_import(path, profile, sink, sheet_name=sheet_name, chunk_rows=chunk_rows,
                            stop_after=stop_after)
    return ImportResult(lines=sink.all_lines, issues=sink.all_issues, summary=summary)


def stream_import(path: Path | str, profile: ImportProfile, sink: ImportSink, *,
                  sheet_name: str | None = None, chunk_rows: int = CHUNK_ROWS,
                  max_rows: int | None = None, stop_after: int | None = None) -> ImportSummary:
    """Importa el archivo por bloques: entrega líneas e incidencias a `sink`.

    Las incidencias llegan en el orden del archivo, y las notas sobre toda la carga
    al final. Si el archivo supera `max_rows` filas, se para (sin procesar el resto,
    solo contándolas) y lanza TooManyRows: lo ya entregado se debe deshacer.

    Con `stop_after`, solo se tienen en cuenta las primeras filas, como si el archivo
    terminara ahí: es la vista previa del asistente (preview.py).
    """

    def rows_of(source) -> Iterator[tuple]:
        return source.rows if stop_after is None else islice(source.rows, stop_after)

    path = Path(path)
    copies: dict[int, int] = {}
    conflicts: dict[int, str] = {}
    if "external_line_id" in profile.columns:
        with open_source(path, profile, sheet_name, chunk_rows) as source:
            _check_columns(source.columns, profile)
            copies, conflicts = _line_id_groups(
                rows_of(source), source.columns.index(profile.columns["external_line_id"]),
                source.first_row)

    with open_source(path, profile, sheet_name, chunk_rows) as source:
        _check_columns(source.columns, profile)
        run = _Run(profile, source.columns, sink, chunk_rows, copies, conflicts,
                   ImportSummary(file_name=path.name, file_sha256=file_sha256(path)))
        rows = enumerate(rows_of(source))
        for offset, raw in rows:
            if max_rows is not None and offset >= max_rows:
                raise TooManyRows(offset + 1 + sum(1 for _ in rows), max_rows)
            run.row(source.first_row + offset, raw)
    return run.finish()


class _Run:
    """El estado de una importación mientras se recorre el archivo."""

    def __init__(self, profile: ImportProfile, columns: list, sink: ImportSink, chunk_rows: int,
                 copies: dict[int, int], conflicts: dict[int, str], summary: ImportSummary) -> None:
        self.profile = profile
        self.ctx = _Context.for_profile(profile)
        self.fields = list(profile.columns)
        self.positions = [columns.index(profile.columns[f]) for f in self.fields]
        self.key_positions = ([columns.index(profile.columns[f]) for f in profile.duplicate_key]
                              if profile.duplicate_key else None)
        self.sink = sink
        self.chunk_rows = chunk_rows
        self.copies = copies
        self.conflicts = conflicts
        self.summary = summary
        if "cost_amount" in profile.columns:
            summary.lines_without_cost = 0
        self.lines: list[CanonicalLine] = []
        self.issues: list[Issue] = []
        self.first_seen: dict[bytes, int] = {}
        self.uppercased: set[str] = set()
        self.line_types: Counter = Counter()
        self.amounts: dict[tuple[str, LineType], Decimal] = {}
        self.currencies: set[str] = set()
        self.rows_with_warnings = 0
        # D97: el pedido en curso, lo que se le completa y sus importes.
        self.order: _Order | None = None
        self.amount_fields = [f for f, _, _ in ORDER_AMOUNTS if f in profile.columns]
        self.by_order = bool(self.amount_fields or profile.fill_down)
        self.orders_not_counted = 0
        # D3: primera venta por (cliente, producto) y las cancelaciones con cliente.
        self.first_sale: dict[tuple[str, str | None], datetime] = {}
        self.cancellations: list[tuple[str, str | None, datetime]] = []

    def row(self, row: int, raw: tuple) -> None:
        summary = self.summary
        summary.rows_read += 1
        key = _row_key(raw)
        if all(v is None for v in key):
            summary.rows_empty += 1
            return
        if row in self.copies:
            summary.rows_duplicate_line_id += 1
            self._issue(Issue(Level.INFO, "duplicate_line_id",
                              msg("descartada: copia exacta de la fila {row}, con el mismo "
                                  "identificador de línea", row=self.copies[row]),
                              row, "external_line_id"))
            return
        if row in self.conflicts:
            summary.rows_with_errors += 1
            self._issue(Issue(Level.ERROR, "conflicting_line_id", self.conflicts[row], row,
                              "external_line_id"))
            return

        values = {name: raw[pos] for name, pos in zip(self.fields, self.positions)}
        order = self._order_of(values, row) if self.by_order else None
        outcome = transform_row(values, row, self.ctx)
        for issue in outcome.issues:
            self._issue(issue)
        if outcome.line is None:
            summary.rows_with_errors += 1
            return

        warned = any(issue.level == Level.WARNING for issue in outcome.issues)
        # Posibles duplicados (D4): si la línea tiene ID propio, ya se comprobó arriba.
        if outcome.line.external_line_id is None:
            duplicate_key = (tuple(key[p] for p in self.key_positions) if self.key_positions
                             else key)
            duplicate_of = self.first_seen.setdefault(_digest(duplicate_key), row)
            if duplicate_of != row:
                summary.possible_duplicates += 1
                warned = True
                self._issue(Issue(Level.WARNING, "possible_duplicate",
                                  msg("posible duplicado: coincide con la fila {row}", row=duplicate_of), row))
        if warned:
            self.rows_with_warnings += 1
        if outcome.uppercased_from:
            self.uppercased.add(outcome.uppercased_from)
        if outcome.sign_forced:
            summary.lines_with_forced_sign += 1
        summary.rows_imported += 1
        self._line(outcome.line)
        if order is not None:
            self._order_lines(order, outcome.line, values)

    def _order_of(self, values: dict[str, object], row: int) -> _Order:
        """El pedido de la fila, ya completada con los datos de su primera fila, y con los
        importes del pedido que traiga apuntados."""
        try:
            document_id = parse_identifier(values.get("document_id"))
        except ParseError:
            document_id = None
        order = self.order
        if order is not None and document_id is not None and order.document_id == document_id:
            for name in self.profile.fill_down:
                if name in values and is_missing(values[name]):
                    values[name] = order.first[name]
        else:
            self._close_order()
            order = self.order = _Order(document_id, dict(values))
        for name in self.amount_fields:
            self._note_amount(order, name, values[name], row)
        return order

    def _note_amount(self, order: _Order, name: str, raw: object, row: int) -> None:
        lost, repeated, _with_value = _ORDER_AMOUNT_TEXTS[name]
        try:
            value = parse_decimal(raw, self.profile.decimal_separator,
                                  self.profile.thousands_separator)
            if value is not None and value.copy_abs() > _MAX_MONEY:
                raise ParseError(msg("«{value}» es demasiado grande", value=str(raw)))
        except ParseError as exc:
            self._issue(Issue(Level.WARNING, "order_amount_lost",
                              msg(lost, problem=str(exc)), row, name))
            return
        if not value:
            return
        value = value.copy_abs()
        first = order.amounts.setdefault(name, (value, row))
        # Repetido en cada artículo es el mismo importe: cuenta una vez.
        if first[0] != value:
            self._issue(Issue(Level.WARNING, "order_amount_ignored",
                              msg(repeated, first=str(first[0]), row=first[1], value=str(value)),
                              row, name))

    def _order_lines(self, order: _Order, main: CanonicalLine,
                     values: dict[str, object]) -> None:
        shipping_back = _shipping_given_back(order, main)
        for name, (value, row) in order.amounts.items():
            if name in order.added:
                continue
            order.added.add(name)
            if shipping_back and name in ("order_shipping", "order_refund"):
                value -= shipping_back
                if not value:
                    continue
            if main.status in _NOT_A_SALE:
                order.not_counted = True
                continue
            line = _order_line(main, name, value, values, self.ctx)
            if isinstance(line, str):
                self._lost(name, value, row, line)
            else:
                self._line(line)

    def _lost(self, name: str, value: Decimal, row: int, reason: str) -> None:
        self._issue(Issue(Level.WARNING, "order_amount_lost",
                          msg(_ORDER_AMOUNT_TEXTS[name][2], value=str(value), reason=reason),
                          row, name))

    def _close_order(self) -> None:
        order = self.order
        if order is None:
            return
        self.orders_not_counted += order.not_counted
        for name, (value, row) in order.amounts.items():
            if name not in order.added:
                self._lost(name, value, row, msg("no se ha importado ninguna fila del pedido"))
        self.order = None

    def _line(self, line: CanonicalLine) -> None:
        summary = self.summary
        if line.customer_ref is None:
            summary.lines_without_customer += 1
        if (summary.lines_without_cost is not None and line.cost_amount is None
                and line.line_type in TYPES_WITH_COST):
            summary.lines_without_cost += 1
        self.line_types[line.line_type] += 1
        key = (line.currency, line.line_type)
        self.amounts[key] = self.amounts.get(key, Decimal(0)) + line.amount
        self.currencies.add(line.currency)
        if summary.first_transaction is None or line.transaction_date < summary.first_transaction:
            summary.first_transaction = line.transaction_date
        if summary.last_transaction is None or line.transaction_date > summary.last_transaction:
            summary.last_transaction = line.transaction_date
        if line.customer_ref is not None:
            if line.line_type == LineType.SALE:
                key = (line.customer_ref, line.product_ref)
                if key not in self.first_sale or line.transaction_date < self.first_sale[key]:
                    self.first_sale[key] = line.transaction_date
            elif line.line_type == LineType.CANCELLATION:
                self.cancellations.append(
                    (line.customer_ref, line.product_ref, line.transaction_date))
        self.lines.append(line)
        if len(self.lines) >= self.chunk_rows:
            self._flush()

    def _issue(self, issue: Issue) -> None:
        self.issues.append(issue)
        if len(self.issues) >= self.chunk_rows:
            self._flush()

    def _flush(self) -> None:
        if self.lines:
            self.sink.lines(self.lines)
            self.lines = []
        if self.issues:
            self.sink.issues(self.issues)
            self.issues = []

    def finish(self) -> ImportSummary:
        self._close_order()
        summary = self.summary
        summary.rows_discarded = summary.rows_empty + summary.rows_duplicate_line_id
        summary.rows_with_warnings = self.rows_with_warnings
        summary.product_refs_uppercased = len(self.uppercased)
        summary.line_type_counts = {t: self.line_types[t] for t in LineType if self.line_types[t]}
        summary.currencies = sorted(self.currencies)
        summary.amount_by_currency = {
            currency: {t: self.amounts[currency, t] for t in LineType if (currency, t) in self.amounts}
            for currency in summary.currencies}
        summary.cancellations_without_prior_sale = sum(
            1 for customer, product, when in self.cancellations
            if (sale := self.first_sale.get((customer, product))) is None or sale > when)
        self.issues.extend(_summary_notes(summary, self.profile))
        if self.orders_not_counted:
            self.issues.append(Issue(
                Level.INFO, "order_amounts_not_counted",
                msg_n("{n} pedido anulado o sin pagar: sus descuentos, envíos y reembolsos no se "
                      "importan.",
                      "{n} pedidos anulados o sin pagar: sus descuentos, envíos y reembolsos no se "
                      "importan.", self.orders_not_counted)))
        self._flush()
        return summary


def _summary_notes(summary: ImportSummary, profile: ImportProfile) -> list[Issue]:
    """Las notas de toda la carga, para el usuario (entrada 47): en singular o plural,
    terminadas en punto y sin citar las decisiones internas (D…)."""
    notes = []

    def note(code: str, message: str) -> None:
        notes.append(Issue(Level.INFO, code, message))

    if summary.rows_empty:
        note("empty_rows", msg_n("{n} fila completamente vacía descartada.",
                                 "{n} filas completamente vacías descartadas.", summary.rows_empty))
    if summary.rows_duplicate_line_id:
        note("duplicate_line_ids", msg_n(
            "{n} fila descartada por ser copia exacta de otra con el mismo identificador de línea.",
            "{n} filas descartadas por ser copias exactas de otra con el mismo identificador de línea.",
            summary.rows_duplicate_line_id))
    if summary.lines_without_customer:
        note("lines_without_customer", msg_n(
            "{n} línea sin cliente: se importa, pero no participa en los análisis por cliente.",
            "{n} líneas sin cliente: se importan, pero no participan en los análisis por cliente.",
            summary.lines_without_customer))
    if summary.lines_without_cost:
        note("lines_without_cost", msg_n(
            "{n} venta, anulación o devolución sin coste: se importa, pero no cuenta en el margen.",
            "{n} ventas, anulaciones o devoluciones sin coste: se importan, pero no cuentan en el "
            "margen.", summary.lines_without_cost))
    if summary.lines_with_forced_sign:
        note("forced_sign", msg_n(
            "{n} línea con el signo cambiado por una regla del perfil (por ejemplo, devoluciones "
            "exportadas en positivo).",
            "{n} líneas con el signo cambiado por una regla del perfil (por ejemplo, devoluciones "
            "exportadas en positivo).", summary.lines_with_forced_sign))
    if summary.product_refs_uppercased:
        note("product_refs_uppercased", msg_n(
            "{n} código de producto pasado a mayúsculas para unificarlo.",
            "{n} códigos de producto pasados a mayúsculas para unificarlos.",
            summary.product_refs_uppercased))
    if summary.cancellations_without_prior_sale:
        note("cancellations_without_prior_sale", msg_n(
            "{n} cancelación sin una venta previa del mismo cliente y producto en el archivo: "
            "resta en su propia fecha.",
            "{n} cancelaciones sin una venta previa del mismo cliente y producto en el archivo: "
            "restan en su propia fecha.", summary.cancellations_without_prior_sale))
    if profile.tax_mode == "unknown":
        note("tax_mode_unknown", msg("el perfil no indica si los importes incluyen impuestos: "
                                     "se guardan tal como vienen."))
    return notes
