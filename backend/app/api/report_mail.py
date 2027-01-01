"""Endpoints del informe por correo (D90): la suscripción de cada miembro y, sin sesión, el
enlace para dejar de recibirlo."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CompanyAccessDep, CurrentUser, MailerDep, SessionDep
from app.core.config import get_settings
from app.i18n import N_, _
from app.schemas.report_mail import (SubscriptionIn, SubscriptionOut, UnsubscribeIn,
                                     UnsubscribeInfoOut)
from app.services import alert_mail, auth, report_mail, scheduled_downloads

router = APIRouter(tags=["informe por correo"])

NO_MAIL = N_("Esta instalación no envía correos.")


@router.get("/companies/{company_id}/report-subscription", response_model=SubscriptionOut)
def get_subscription(access: CompanyAccessDep, user: CurrentUser, session: SessionDep,
                     mailer: MailerDep):
    """Si quien pregunta recibe el informe de esta empresa, y si puede apuntarse."""
    return _out(session, access, user, mailer)


@router.put("/companies/{company_id}/report-subscription", response_model=SubscriptionOut)
def put_subscription(data: SubscriptionIn, access: CompanyAccessDep, user: CurrentUser,
                     session: SessionDep, mailer: MailerDep):
    """Se apunta, cambia la frecuencia o se borra, cada uno lo suyo. La cuenta compartida no."""
    if mailer is None and data.frequency is not None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_MAIL))
    report_mail.subscribe(session, company_id=access.company_id, user_id=user.id,
                          frequency=data.frequency)
    return _out(session, access, user, mailer)


def _out(session, access, user, mailer) -> SubscriptionOut:
    return SubscriptionOut(
        available=mailer is not None and not auth.is_shared_account(get_settings(), user.email),
        frequency=report_mail.subscription(session, company_id=access.company_id, user_id=user.id),
        email=user.email)


@router.post("/report-unsubscribe/info", response_model=UnsubscribeInfoOut,
             response_model_exclude_none=True)
def unsubscribe_info(data: UnsubscribeIn, session: SessionDep):
    """De qué empresa es un enlace de baja. No cambia nada: los antivirus abren los enlaces."""
    try:
        company, frequency = report_mail.by_token(session, data.token)
        report = None
    except report_mail.UnsubscribeLinkInvalid:
        try:
            company, frequency, report = scheduled_downloads.by_token(session, data.token)
        except report_mail.UnsubscribeLinkInvalid:
            return UnsubscribeInfoOut(company=alert_mail.by_token(session, data.token), alerts=True)
    return UnsubscribeInfoOut(company=company, frequency=frequency, report=report)


@router.post("/report-unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(data: UnsubscribeIn, session: SessionDep):
    """Deja de enviarlo. Lo protege el token del enlace, como una invitación."""
    try:
        report_mail.unsubscribe(session, data.token)
    except report_mail.UnsubscribeLinkInvalid:
        try:
            scheduled_downloads.unsubscribe(session, data.token)
        except report_mail.UnsubscribeLinkInvalid:
            alert_mail.unsubscribe(session, data.token)
