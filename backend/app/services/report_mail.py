"""El informe por correo (mejora 25, D90): quién lo recibe, cuándo toca y qué dice.

- Solo miembros: la suscripción cuelga de la pertenencia y se borra con ella.
- El semanal resume la última semana completa de la empresa (D114), y el mensual el último
  mes completo, en la zona horaria de la empresa.
- Los datos llegan por archivos: se envía cuando llegan hasta el final del periodo o, si no,
  pasados unos días (GRACE), con lo que haya. Sin ninguna venta en el periodo, nada. Nunca
  antes de las SEND_HOUR. Deja de intentarse cuando termina el periodo siguiente.
- Cada periodo se envía una vez: se reserva en la base de datos antes de enviarlo, así que
  dos trabajadores, o uno que se reinicia, no lo repiten. Si el correo falla, se libera.

El trabajador usa el rol propietario: aquí el filtro por empresa lo pone el código.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from sqlalchemy import delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Company, ReportFrequency, ReportSubscription, User
from app.services import activity
from app.services.activity import Action
from app.services import auth, indicators, targets
from app.services.access import AccessDenied, CompanyAccess, require_access
from app.services.errors import NotFound
from app.services.mail import Mail, Mailer, MailError

logger = logging.getLogger("insightflow.reports")

SEND_HOUR = 8
# Cuánto se espera a que lleguen los datos del final del periodo.
GRACE = {ReportFrequency.WEEKLY: timedelta(days=3), ReportFrequency.MONTHLY: timedelta(days=7)}

_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
           "septiembre", "octubre", "noviembre", "diciembre")


class UnsubscribeLinkInvalid(NotFound):
    def __init__(self) -> None:
        super().__init__("este enlace ya no vale: puede que ya no recibas el informe")


def last_period(frequency: ReportFrequency, today: date,
                week_start: int = 0) -> tuple[date, date]:
    """La última semana de la empresa (D114; por defecto, de lunes a domingo) o el último mes
    que ya han terminado."""
    if frequency is ReportFrequency.WEEKLY:
        end = today - timedelta(days=(today.weekday() - week_start) % 7 + 1)
        return end - timedelta(days=6), end
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


# --- La suscripción ---------------------------------------------------------------------

def subscription(session: Session, *, company_id: uuid.UUID,
                 user_id: uuid.UUID) -> ReportFrequency | None:
    return session.scalar(select(ReportSubscription.frequency).where(
        ReportSubscription.company_id == company_id, ReportSubscription.user_id == user_id))


def subscribe(session: Session, *, company_id: uuid.UUID, user_id: uuid.UUID,
              frequency: ReportFrequency | None) -> None:
    """Se apunta, cambia de frecuencia o, sin ella, se borra. Cada uno, solo lo suyo."""
    if frequency is None:
        changed = session.execute(delete(ReportSubscription).where(
            ReportSubscription.company_id == company_id, ReportSubscription.user_id == user_id)).rowcount
        action = Action.REPORT_UNSUBSCRIBED
    else:
        action = Action.REPORT_SUBSCRIBED
        changed = session.execute(
            insert(ReportSubscription)
            .values(company_id=company_id, user_id=user_id, frequency=frequency,
                    token=secrets.token_urlsafe(32))
            .on_conflict_do_update(
                index_elements=[ReportSubscription.company_id, ReportSubscription.user_id],
                set_={"frequency": frequency, "sent_through": None},
                where=ReportSubscription.frequency != frequency)).rowcount
    if changed:
        activity.record(session, company_id=company_id, user_id=user_id, action=action,
                        detail=frequency.value if frequency else "")
    session.commit()


def by_token(session: Session, token: str) -> tuple[str, ReportFrequency]:
    """La empresa y la frecuencia de un enlace de baja, sin cambiar nada."""
    row = session.execute(
        select(Company.name, ReportSubscription.frequency)
        .join(Company, Company.id == ReportSubscription.company_id)
        .where(ReportSubscription.token == token)).first()
    if row is None:
        raise UnsubscribeLinkInvalid
    return row.name, row.frequency


def unsubscribe(session: Session, token: str) -> None:
    removed = session.execute(delete(ReportSubscription).where(ReportSubscription.token == token)
                              .returning(ReportSubscription.company_id, ReportSubscription.user_id)).first()
    if removed is None:
        raise UnsubscribeLinkInvalid
    activity.record(session, company_id=removed.company_id, user_id=removed.user_id,
                    action=Action.REPORT_UNSUBSCRIBED)
    session.commit()


# --- El envío ----------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Pending:
    company_id: uuid.UUID
    user_id: uuid.UUID
    frequency: ReportFrequency
    token: str
    sent_through: date | None
    email: str
    company: str
    timezone: str
    week_start: int


def send_due(session: Session, *, mailer: Mailer, settings: Settings, now: datetime) -> int:
    """Envía los informes que toquen ahora. Devuelve cuántos."""
    rows = session.execute(
        select(ReportSubscription.company_id, ReportSubscription.user_id,
               ReportSubscription.frequency, ReportSubscription.token,
               ReportSubscription.sent_through, User.email, Company.name, Company.timezone,
               Company.week_start)
        .join(User, User.id == ReportSubscription.user_id)
        .join(Company, Company.id == ReportSubscription.company_id)
        .where(Company.delete_after.is_(None))).all()
    return sum(_send_one(session, _Pending(*row), mailer, settings, now) for row in rows)


def _send_one(session: Session, pending: _Pending, mailer: Mailer, settings: Settings,
              now: datetime) -> bool:
    local = now.astimezone(ZoneInfo(pending.timezone))
    start, end = last_period(pending.frequency, local.date(), pending.week_start)
    if (pending.sent_through is not None and pending.sent_through >= end
            or local.hour < SEND_HOUR or auth.is_shared_account(settings, pending.email)):
        return False
    try:
        access = require_access(session, user_id=pending.user_id, company_id=pending.company_id,
                                now=now)
        mail = _mail(session, access, pending, settings, start, end, local.date())
    except (AccessDenied, ValueError) as exc:
        logger.warning("No se puede preparar un informe: %s", exc)
        return False
    if mail is None:
        return False

    mine = ((ReportSubscription.company_id == pending.company_id)
            & (ReportSubscription.user_id == pending.user_id))
    claimed = session.scalar(
        update(ReportSubscription)
        .where(mine, ReportSubscription.frequency == pending.frequency,
               or_(ReportSubscription.sent_through.is_(None),
                   ReportSubscription.sent_through < end))
        .values(sent_through=end).returning(ReportSubscription.user_id))
    session.commit()
    if claimed is None:         # Lo ha cogido otro trabajador, o se ha borrado.
        return False
    try:
        mailer.send(mail)
    except MailError as exc:
        session.execute(update(ReportSubscription).where(mine, ReportSubscription.sent_through == end)
                        .values(sent_through=pending.sent_through))
        session.commit()
        logger.warning("No se ha podido enviar un informe; se reintentará: %s", exc)
        return False
    return True


# --- El correo ---------------------------------------------------------------------------

def _mail(session: Session, access: CompanyAccess, pending: _Pending, settings: Settings,
          start: date, end: date, today: date) -> Mail | None:
    """El correo del periodo, o None si aún no toca o no tiene ventas."""
    last_day = indicators.coverage(session, access=access).last_day
    if last_day is None or (last_day < end and today <= end + GRACE[pending.frequency]):
        return None
    monthly = pending.frequency is ReportFrequency.MONTHLY
    if monthly:
        before_end = start - timedelta(days=1)
        summary = indicators.summary(
            session, access=access, date_from=start, date_to=end,
            compare=indicators.Comparison.CUSTOM, compare_from=before_end.replace(day=1),
            compare_to=before_end)
        title, compared = f"resumen de {_month(start)}", _month(before_end)
    else:
        summary = indicators.summary(session, access=access, date_from=start, date_to=end)
        title, compared = f"resumen de la semana del {start:%d/%m/%Y} al {end:%d/%m/%Y}", "la semana anterior"
    if not summary.current.by_currency:
        return None

    goals = {}
    if monthly:
        goals = {item.currency: item
                 for item in targets.progress(session, access=access, month=start).items}
    changes = {block.currency: block for block in summary.changes or []}
    blocks = []
    for block in summary.current.by_currency:
        change = changes.get(block.currency)
        lines = [_figure("Ventas netas", block.net_sales, change and change.net_sales, compared,
                         block.currency),
                 _figure("Pedidos", block.orders, change and change.orders, compared),
                 _figure("Unidades", block.units, change and change.units, compared),
                 _figure("Importe medio", block.average_order_value,
                         change and change.average_order_value, compared, block.currency)]
        goal = goals.get(block.currency)
        if goal:
            lines.append(f"Objetivo: {_number(goal.percent, 1)} % del objetivo de "
                         f"{_number(goal.target, 2)} {goal.currency}")
        blocks.append((block.currency, lines))

    site = settings.app_url.rstrip("/")
    report = f"{site}/empresas/{pending.company_id}/informe?mes={end:%Y-%m}"
    leave = f"{site}/baja-informe#{pending.token}"
    company = " ".join(pending.company.split())
    note = f"Datos hasta el {last_day:%d/%m/%Y}: el periodo está incompleto." if last_day < end else ""
    return Mail(to=pending.email, subject=f"{company}: {title}",
                text=_text(company, title, note, blocks, report, leave),
                html=_html(company, title, note, blocks, report, leave))


def _text(company, title, note, blocks, report, leave) -> str:
    parts = [f"{company}: {title}"]
    if note:
        parts.append(note)
    parts += ["\n".join([f"Ventas en {currency}", *lines]) for currency, lines in blocks]
    parts += [f"Informe completo del mes (hay que entrar en InsightFlow):\n{report}",
              f"Para dejar de recibir este correo:\n{leave}"]
    return "\n\n".join(parts) + "\n"


def _html(company, title, note, blocks, report, leave) -> str:
    body = "".join(f"<h2 style=\"font-size:16px\">Ventas en {escape(currency)}</h2><ul>"
                   + "".join(f"<li>{escape(line)}</li>" for line in lines) + "</ul>"
                   for currency, lines in blocks)
    return (f"<!doctype html><html lang=\"es\"><body style=\"font-family:sans-serif\">"
            f"<h1 style=\"font-size:20px\">{escape(company)}: {escape(title)}</h1>"
            + (f"<p>{escape(note)}</p>" if note else "") + body
            + f"<p><a href=\"{escape(report)}\">Ver el informe completo del mes</a></p>"
              f"<p style=\"font-size:12px\"><a href=\"{escape(leave)}\">Dejar de recibir este correo</a></p>"
              "</body></html>")


def _figure(name, value, change, compared: str, currency: str | None = None) -> str:
    if not value.available:
        return f"{name}: no disponible ({value.reason})"
    text = (f"{_number(value.value, 2)} {currency}" if currency
            else _number(value.value, 0 if value.value == int(value.value) else 2))
    if change is None or not change.available:
        return f"{name}: {text}"
    sign = "+" if change.value > 0 else ""
    return f"{name}: {text} ({sign}{_number(change.value, 1)} % frente a {compared})"


def _number(value: Decimal | int, decimals: int) -> str:
    """12.345,60, como en la aplicación."""
    return f"{Decimal(value):,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def _month(day: date) -> str:
    return f"{_MONTHS[day.month - 1]} de {day.year}"
