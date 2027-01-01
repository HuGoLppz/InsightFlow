"""Los avisos por correo (D144): a quien lo pide, los nuevos de una empresa, juntos en un correo.

Como el informe (report_mail.py): solo miembros, cada envío se reserva antes de hacerlo, y el
enlace de baja no pide entrar. Solo los avisos posteriores a apuntarse; uno que se retira antes de
enviarse no sale. Nunca antes de las SEND_HOUR en la zona de la empresa.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import i18n
from app.core.config import Settings
from app.i18n import _, _n
from app.models import Alert, AlertSubscription, Company, User
from app.services import activity, auth
from app.services.access import AccessDenied, require_access
from app.services.activity import Action
from app.services.mail import Mail, Mailer, MailError
from app.services.report_mail import SEND_HOUR, UnsubscribeLinkInvalid

logger = logging.getLogger("insightflow.alerts")


def is_subscribed(session: Session, *, company_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    return session.scalar(select(AlertSubscription.user_id).where(
        AlertSubscription.company_id == company_id, AlertSubscription.user_id == user_id)) is not None


def subscribe(session: Session, *, company_id: uuid.UUID, user_id: uuid.UUID, wanted: bool) -> None:
    """Se apunta o se borra, cada uno lo suyo. Hace commit."""
    if wanted:
        changed = session.execute(
            insert(AlertSubscription).values(company_id=company_id, user_id=user_id, token=secrets.token_urlsafe(32))
            .on_conflict_do_nothing()).rowcount
    else:
        changed = session.execute(delete(AlertSubscription).where(
            AlertSubscription.company_id == company_id, AlertSubscription.user_id == user_id)).rowcount
    if changed:
        activity.record(session, company_id=company_id, user_id=user_id,
                        action=Action.ALERTS_SUBSCRIBED if wanted else Action.ALERTS_UNSUBSCRIBED)
    session.commit()


def by_token(session: Session, token: str) -> str:
    """La empresa de un enlace de baja, sin cambiar nada."""
    name = session.scalar(select(Company.name).join(AlertSubscription, AlertSubscription.company_id == Company.id)
                          .where(AlertSubscription.token == token))
    if name is None:
        raise UnsubscribeLinkInvalid
    return name


def unsubscribe(session: Session, token: str) -> None:
    removed = session.execute(delete(AlertSubscription).where(AlertSubscription.token == token)
                              .returning(AlertSubscription.company_id, AlertSubscription.user_id)).first()
    if removed is None:
        raise UnsubscribeLinkInvalid
    activity.record(session, company_id=removed.company_id, user_id=removed.user_id,
                    action=Action.ALERTS_UNSUBSCRIBED)
    session.commit()


def send_due(session: Session, *, mailer: Mailer, settings: Settings, now: datetime) -> int:
    """Envía los avisos que aún no han salido. Devuelve cuántos correos."""
    rows = session.execute(
        select(AlertSubscription.company_id, AlertSubscription.user_id, AlertSubscription.token,
               AlertSubscription.sent_through, User.email, User.language, Company.name, Company.timezone)
        .join(User, User.id == AlertSubscription.user_id)
        .join(Company, Company.id == AlertSubscription.company_id)
        .where(Company.delete_after.is_(None),
               select(Alert.id).where(Alert.company_id == AlertSubscription.company_id, Alert.retired_at.is_(None),
                                      Alert.created_at > AlertSubscription.sent_through).exists())).all()
    return sum(_send_one(session, row, mailer, settings, now) for row in rows)


def _send_one(session: Session, row, mailer: Mailer, settings: Settings, now: datetime) -> bool:
    local = now.astimezone(ZoneInfo(row.timezone))
    if local.hour < SEND_HOUR or auth.is_shared_account(settings, row.email):
        return False
    try:
        require_access(session, user_id=row.user_id, company_id=row.company_id, now=now)
    except AccessDenied:
        return False
    alerts = list(session.scalars(
        select(Alert).where(Alert.company_id == row.company_id, Alert.retired_at.is_(None),
                            Alert.created_at > row.sent_through)
        .order_by(Alert.created_at, Alert.kind, Alert.currency)))
    with i18n.use(row.language):        # El de quien lo recibe (D119).
        mail = _mail(row, alerts, settings, local.date())
    mine = (AlertSubscription.company_id == row.company_id) & (AlertSubscription.user_id == row.user_id)
    through = max(alert.created_at for alert in alerts)
    claimed = session.scalar(update(AlertSubscription)
                             .where(mine, AlertSubscription.sent_through == row.sent_through)
                             .values(sent_through=through).returning(AlertSubscription.user_id))
    session.commit()
    if claimed is None:         # Lo ha cogido otro trabajador, o se ha borrado.
        return False
    try:
        mailer.send(mail)
    except MailError as exc:
        session.execute(update(AlertSubscription).where(mine, AlertSubscription.sent_through == through)
                        .values(sent_through=row.sent_through))
        session.commit()
        logger.warning("No se han podido enviar unos avisos; se reintentará: %s", exc)
        return False
    return True


def _mail(row, alerts: list[Alert], settings: Settings, today) -> Mail:
    site = settings.app_url.rstrip("/")
    company = " ".join(row.name.split())
    title = _n("{company}: {n} aviso nuevo", "{company}: {n} avisos nuevos", len(alerts), company=company)
    texts = [_text(alert, today) for alert in alerts]
    see, leave = f"{site}/empresas/{row.company_id}/avisos", f"{site}/baja-informe#{row.token}"
    plain = "\n\n".join([title, *texts, _("Ver los avisos (hay que entrar en InsightFlow):") + f"\n{see}",
                         _("Para dejar de recibir este correo:") + f"\n{leave}"]) + "\n"
    html = (f"<!doctype html><html lang=\"{i18n.language()}\"><body style=\"font-family:sans-serif\">"
            f"<h1 style=\"font-size:20px\">{escape(title)}</h1><ul>"
            + "".join(f"<li>{escape(text)}</li>" for text in texts)
            + f"</ul><p><a href=\"{escape(see)}\">{escape(_('Ver los avisos'))}</a></p>"
              f"<p style=\"font-size:12px\"><a href=\"{escape(leave)}\">{escape(_('Dejar de recibir este correo'))}</a>"
              "</p></body></html>")
    return Mail(to=row.email, subject=title, text=plain, html=html)


def _text(alert: Alert, today) -> str:
    """Lo mismo que dice la pantalla de avisos."""
    if alert.kind == "no_data":
        return _("Han pasado {days} días desde la última venta importada, la del {day}.",
                 days=(today - alert.period).days, day=i18n.day(alert.period))
    data = alert.data
    value, reference = (i18n.money(Decimal(data[key]), alert.currency) for key in ("value", "reference"))
    if alert.kind == "sales_drop":
        return _("En {month} vendiste {value}, un {percent} menos que el mes anterior ({reference}).",
                 month=i18n.month(alert.period), value=value, reference=reference,
                 percent=i18n.percent(abs(Decimal(data["change_pct"]))))
    return _("En {month} te devolvieron {value}; lo habitual son {reference} al mes.",
             month=i18n.month(alert.period), value=value, reference=reference)
