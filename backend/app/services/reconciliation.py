"""Cuadrar el total del programa de la tienda con las ventas netas (D91).

Se escribe el total que da ese programa y qué incluye. De ahí salen las líneas que él cuenta, y
la diferencia con las ventas netas se reparte por motivos que se pueden calcular exactamente:

    total que debería dar el programa = ventas netas + suma de los motivos
    sin explicar                      = total escrito − total que debería dar

Lo incierto (posibles repetidas, cargas sin confirmar, filas con error) se enseña aparte y no se
resta: lo que queda sin explicar no se reparte nunca. No se guarda nada.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Select, and_, case, func, or_, select, tuple_
from sqlalchemy.orm import Session, aliased

from app.i18n import N_, _
from app.models import BatchStatus, Company, ImportBatch, ImportIssue, SalesLine
from app.services.access import CompanyAccess, Permission
from app.services.analysis import lines_in_period
from app.services.imports.canonical import LineType
from app.services.imports.overlaps import same_line
from app.services.indicators import NET_SALES_TYPES
from app.services.places import EVERYWHERE, Place

_GIVEN_BACK = (LineType.CANCELLATION, LineType.RETURN)
_OTHER = (LineType.FEE, LineType.FINANCIAL_ADJUSTMENT, LineType.OTHER)
_ZERO = Decimal(0)

REASONS = {
    "returns": (N_("Devoluciones y anulaciones"),
                N_("InsightFlow las resta de las ventas y tu total no.")),
    "discounts": (N_("Descuentos"), N_("InsightFlow los resta de las ventas y tu total no.")),
    "shipping": (N_("Envíos"),
                 N_("Tu total los suma. InsightFlow no los cuenta como venta de productos.")),
    "other": (N_("Comisiones, ajustes y otros conceptos"),
              N_("Tu total los suma. InsightFlow los deja fuera: entre ellos están las líneas sin "
                 "clasificar, como los pedidos pendientes.")),
    "tax": (N_("Impuestos"), N_("Tu total los lleva. InsightFlow cuenta las ventas sin impuestos.")),
}


@dataclass(frozen=True, slots=True)
class Options:
    """Qué incluye el total que da el programa de la tienda."""
    includes_tax: bool = True
    includes_shipping: bool = False
    after_returns: bool = True          # Ya tiene restadas las devoluciones y anulaciones.
    after_discounts: bool = True        # Ya tiene restados los descuentos.
    includes_other: bool = False


@dataclass(frozen=True, slots=True)
class Reason:
    key: str
    label: str
    explanation: str
    amount: Decimal | None      # None si no se puede calcular con exactitud.
    lines: int
    unknown_lines: int          # Líneas de este motivo cuyo importe no se sabe: no van en la cifra.


@dataclass(frozen=True, slots=True)
class CheckBatch:
    batch_id: uuid.UUID
    source_filename: str
    lines: int
    amount: Decimal | None


@dataclass(frozen=True, slots=True)
class Check:
    """Algo que puede explicar lo que falta, pero que no se sabe seguro: no se resta."""
    key: str
    label: str
    explanation: str
    lines: int
    amount: Decimal | None
    batches: list[CheckBatch] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Reconciliation:
    timezone: str
    currency: str
    date_from: date
    date_to: date
    total: Decimal
    net_sales: Decimal
    difference: Decimal         # total − ventas netas.
    reasons: list[Reason]
    expected: Decimal           # Ventas netas más los motivos.
    unexplained: Decimal        # total − expected.
    matches: bool               # Cuadra al céntimo.
    checks: list[Check]
    hints: list[str]


@dataclass(slots=True)
class _Sums:
    """Lo que suman unas líneas, separado en los motivos."""
    net: Decimal = _ZERO
    value: Decimal = _ZERO          # Lo que cuenta el programa de la tienda.
    amounts: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict)
    unknown: dict = field(default_factory=dict)
    left_out: Decimal = _ZERO       # Conceptos que ni uno ni otro cuentan.
    left_out_lines: int = 0
    unknown_tax_mode: int = 0

    def add(self, key: str, amount: Decimal, lines: int, unknown: int = 0) -> None:
        self.amounts[key] = self.amounts.get(key, _ZERO) + amount
        self.lines[key] = self.lines.get(key, 0) + lines
        self.unknown[key] = self.unknown.get(key, 0) + unknown


def compare(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
            date_to: date, total: Decimal, options: Options,
            place: Place = EVERYWHERE) -> Reconciliation:
    access.require(Permission.VIEW)

    def period(start: date, end: date):
        tz, query = lines_in_period(session, access, start, end, place)
        return tz, query.where(SalesLine.currency == currency)

    tz, lines = period(date_from, date_to)
    sums = _sum(session, lines, options)
    reasons = []
    for key, (label, explanation) in ((k, (_(a), _(b))) for k, (a, b) in REASONS.items()):
        count, unknown = sums.lines.get(key, 0), sums.unknown.get(key, 0)
        amount = sums.amounts[key] if count else None
        if amount or unknown:
            reasons.append(Reason(key, label, explanation, amount, count, unknown))
    expected = sums.net + sum((r.amount for r in reasons if r.amount is not None), _ZERO)
    unexplained = total - expected
    matches = abs(unexplained) < Decimal("0.005")

    pending = _pending(session, access, date_from, date_to, currency, place)
    checks = [check for check in (
        _duplicates(session, access, lines, options),
        _pending_check(session, pending, options),
        _errors(session, access, lines, pending),
        _left_out(sums),
        _processing(session, access)) if check is not None]

    hints = [] if matches else _hints(session, period, lines, options, sums, unexplained,
                                      date_from, date_to, tz.key)
    return Reconciliation(tz.key, currency, date_from, date_to, total, sums.net,
                          total - sums.net, reasons, expected, unexplained, matches, checks, hints)


def _sum(session: Session, lines: Select, options: Options) -> _Sums:
    """Agrupa las líneas por tipo, signo e impuestos y las reparte en motivos."""
    mode = func.coalesce(ImportBatch.profile_snapshot["tax_mode"].astext, "unknown")
    negative = SalesLine.amount < 0
    discounted = SalesLine.discount_amount > 0
    signed_discount = case((negative, -SalesLine.discount_amount), else_=SalesLine.discount_amount)
    # Un descuento se anotó como venía en el archivo, con impuestos o sin ellos.
    other_basis = and_(discounted, func.coalesce(SalesLine.tax_amount, 0) != 0,
                       mode == ("excluded" if options.includes_tax else "included"))
    rows = session.execute(lines.with_only_columns(
        SalesLine.line_type, negative.label("negative"), mode.label("mode"),
        func.count(), func.sum(SalesLine.amount),
        func.coalesce(func.sum(SalesLine.tax_amount), 0),
        func.count().filter(SalesLine.tax_amount.is_(None), SalesLine.amount != 0),
        func.coalesce(func.sum(signed_discount).filter(discounted, ~other_basis), 0),
        func.count().filter(discounted, ~other_basis),
        func.count().filter(other_basis))
        .group_by(SalesLine.line_type, "negative", "mode")).all()

    sums = _Sums()
    for (kind, is_negative, tax_mode, count, amount, tax, without_tax,
         discount, with_discount, unknown_discount) in rows:
        if kind in NET_SALES_TYPES:
            sums.net += amount
        if tax_mode == "unknown":
            sums.unknown_tax_mode += count

        if kind in _GIVEN_BACK:
            counted = options.after_returns
            if not counted:
                sums.add("returns", -amount, count)
        elif kind == LineType.DISCOUNT:
            counted = options.after_discounts
            if not counted:
                sums.add("discounts", -amount, count)
        elif kind == LineType.SHIPPING:
            # Antes de devoluciones, un envío devuelto (en negativo) tampoco está restado.
            counted = options.includes_shipping and (options.after_returns or not is_negative)
            if counted:
                sums.add("shipping", amount, count)
        elif kind in _OTHER:
            counted = options.includes_other
            if counted:
                sums.add("other", amount, count)
            else:
                sums.left_out += amount
                sums.left_out_lines += count
        else:
            counted = kind == LineType.SALE
        if not counted:
            continue

        sums.value += amount
        if not options.after_discounts and kind != LineType.DISCOUNT:
            if with_discount or unknown_discount:
                sums.add("discounts", discount, with_discount, unknown_discount)
            sums.value += discount
        if options.includes_tax:
            sums.add("tax", tax, count - without_tax, without_tax)
            sums.value += tax
    return sums


def _duplicates(session: Session, access: CompanyAccess, lines: Select,
                options: Options) -> Check | None:
    """Filas repetidas dentro de un archivo (D4) o ya contadas en otra carga anterior (D69)."""
    in_file = select(ImportIssue.id).where(
        ImportIssue.company_id == access.company_id,
        ImportIssue.import_batch_id == SalesLine.import_batch_id,
        ImportIssue.source_row_number == SalesLine.source_row_number,
        ImportIssue.code == "possible_duplicate").exists()
    old, earlier = aliased(SalesLine), aliased(ImportBatch)
    in_another = (select(old.id)
                  .join(earlier, and_(earlier.id == old.import_batch_id,
                                      earlier.company_id == old.company_id))
                  .where(old.company_id == access.company_id, same_line(old, SalesLine),
                         earlier.status == BatchStatus.CONFIRMED,
                         tuple_(earlier.confirmed_at, earlier.id)
                         < tuple_(ImportBatch.confirmed_at, ImportBatch.id))
                  .exists())
    batches = _by_batch(session, lines.where(SalesLine.line_type.in_(NET_SALES_TYPES),
                                             or_(in_file, in_another)), options)
    if not batches:
        return None
    return Check("duplicates", _("Posibles filas repetidas"),
                 _("Están contadas. Si de verdad son la misma venta, las ventas bajarían en esta cifra."),
                 sum(b.lines for b in batches), sum(b.amount for b in batches), batches)


def _by_batch(session: Session, lines: Select, options: Options) -> list[CheckBatch]:
    """Lo que contaría el programa de la tienda de cada carga con esas líneas."""
    ids = session.execute(lines.with_only_columns(ImportBatch.id, ImportBatch.source_filename,
                                                  func.count())
                          .group_by(ImportBatch.id).order_by(ImportBatch.created_at,
                                                             ImportBatch.id)).all()
    return [CheckBatch(batch_id, name, count,
                       _sum(session, lines.where(SalesLine.import_batch_id == batch_id), options).value)
            for batch_id, name, count in ids]


def _pending(session: Session, access: CompanyAccess, start: date, end: date, currency: str,
             place: Place) -> Select:
    """Las líneas del periodo de las cargas pendientes de revisar: no cuentan todavía."""
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    query = (select(SalesLine)
             .join(ImportBatch, and_(ImportBatch.id == SalesLine.import_batch_id,
                                     ImportBatch.company_id == SalesLine.company_id))
             .where(SalesLine.company_id == access.company_id, SalesLine.currency == currency,
                    ImportBatch.status == BatchStatus.PENDING_REVIEW,
                    SalesLine.transaction_date >= datetime.combine(start, time.min, tzinfo=tz),
                    SalesLine.transaction_date < datetime.combine(end + timedelta(days=1), time.min,
                                                                  tzinfo=tz)))
    return place.limit(query)


def _pending_check(session: Session, pending: Select, options: Options) -> Check | None:
    batches = _by_batch(session, pending, options)
    if not batches:
        return None
    return Check("pending", _("Cargas sin confirmar"),
                 _("Tienen ventas de este periodo que todavía no cuentan. Si las confirmas, se suman."),
                 sum(b.lines for b in batches), sum(b.amount for b in batches), batches)


def _errors(session: Session, access: CompanyAccess, lines: Select,
            pending: Select) -> Check | None:
    touching = or_(ImportBatch.id.in_(lines.with_only_columns(SalesLine.import_batch_id)),
                   ImportBatch.id.in_(pending.with_only_columns(SalesLine.import_batch_id)))
    rows = session.execute(
        select(ImportBatch.id, ImportBatch.source_filename,
               func.count(ImportIssue.source_row_number.distinct()))
        .join(ImportIssue, and_(ImportIssue.import_batch_id == ImportBatch.id,
                                ImportIssue.company_id == ImportBatch.company_id))
        .where(ImportBatch.company_id == access.company_id, ImportIssue.level == "error", touching)
        .group_by(ImportBatch.id).order_by(ImportBatch.created_at, ImportBatch.id)).all()
    if not rows:
        return None
    return Check("errors", _("Filas con error que no entraron"),
                 _("No se pudieron leer, así que no se sabe cuánto suman ni de qué día son. Son de "
                 "archivos con ventas en este periodo."),
                 sum(count for *_, count in rows), None,
                 [CheckBatch(batch_id, name, count, None) for batch_id, name, count in rows])


def _left_out(sums: _Sums) -> Check | None:
    if not sums.left_out_lines:
        return None
    return Check("left_out", _("Comisiones, ajustes y líneas sin clasificar"),
                 _("Ni InsightFlow ni el total que describes los suman. Si tu programa sí, márcalo "
                 "arriba."), sums.left_out_lines, sums.left_out)


def _processing(session: Session, access: CompanyAccess) -> Check | None:
    count = session.scalar(select(func.count()).where(
        ImportBatch.company_id == access.company_id,
        ImportBatch.status.in_([BatchStatus.QUEUED, BatchStatus.PROCESSING])))
    if not count:
        return None
    return Check("processing", _("Archivos que aún se están leyendo"),
                 _("Todavía no se sabe qué fechas traen. Vuelve a mirar cuando terminen."), count, None)


def _hints(session: Session, period, lines: Select, options: Options, sums: _Sums,
           unexplained: Decimal, date_from: date, date_to: date, zone: str) -> list[str]:
    """Pistas de dónde puede estar lo que falta. No cambian ninguna cifra."""
    hints = []
    cents = Decimal("0.01")

    def day_value(day: date) -> Decimal | None:
        value = _sum(session, period(day, day)[1], options).value
        return value.quantize(cents) if value else None

    gap = unexplained.quantize(cents)
    for day, message in (
            (date_from, N_("La diferencia es justo lo vendido el {day}, el primer día del periodo: "
                           "comprueba si tu programa lo incluye.")),
            (date_to, N_("La diferencia es justo lo vendido el {day}, el último día del periodo: "
                         "comprueba si tu programa lo incluye."))):
        if day_value(day) == -gap:
            hints.append(_(message, day=f"{day:%d/%m/%Y}"))
    for day in (date_from - timedelta(days=1), date_to + timedelta(days=1)):
        if day_value(day) == gap:
            hints.append(_("La diferencia es justo lo vendido el {day}, fuera del periodo: "
                           "puede que tu programa corte los días a otra hora.", day=f"{day:%d/%m/%Y}"))
    if abs(unexplained) < 1:
        hints.append(_("Son céntimos: suele ser el redondeo de los impuestos, línea a línea o sobre el total."))
    first, last = session.execute(lines.with_only_columns(
        func.min(SalesLine.transaction_date), func.max(SalesLine.transaction_date))).one()
    if last is None:
        hints.append(_("InsightFlow no tiene ventas confirmadas en esta moneda y periodo: falta "
                     "importar o confirmar el archivo."))
    else:
        hints.append(_("Las ventas que hay en este periodo van del {first} al {last}. Si tu programa "
                       "tiene ventas fuera de esas fechas, falta un archivo.",
                       first=f"{_local(first, zone):%d/%m/%Y}", last=f"{_local(last, zone):%d/%m/%Y}"))
    without_sale = _cancellations_without_sale(session, lines)
    if without_sale and options.after_returns:
        hints.append(_("Las cargas de este periodo tienen {count} anulaciones sin su venta. "
                       "InsightFlow las resta; tu programa quizá ni las suma ni las resta.",
                       count=without_sale))
    if sums.unknown_tax_mode and not options.includes_tax:
        hints.append(_("En {count} líneas no se sabe si el importe lleva impuestos: "
                       "puede que InsightFlow los esté contando.", count=sums.unknown_tax_mode))
    hints.append(_("Los días se cuentan en la zona horaria {zone}. Comprueba que tu programa usa la misma.",
                   zone=zone))
    return hints


def _local(moment: datetime, zone: str) -> datetime:
    return moment.astimezone(ZoneInfo(zone))


def _cancellations_without_sale(session: Session, lines: Select) -> int:
    summaries = session.scalars(select(ImportBatch.summary).where(
        ImportBatch.id.in_(lines.with_only_columns(SalesLine.import_batch_id))))
    return sum((s or {}).get("cancellations_without_prior_sale", 0) for s in summaries)
