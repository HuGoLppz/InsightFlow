"""Recibir los avisos por correo (D144), cada uno los suyos. La baja, en report_mail.py."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.api.deps import CompanyAccessDep, CurrentUser, MailerDep, SessionDep
from app.api.report_mail import NO_MAIL
from app.core.config import get_settings
from app.i18n import _
from app.services import alert_mail, auth

router = APIRouter(prefix="/companies/{company_id}/alert-subscription", tags=["avisos"])


class AlertSubscriptionIn(BaseModel):
    subscribed: bool


class AlertSubscriptionOut(BaseModel):
    available: bool         # False sin correo configurado (D59) y en la cuenta compartida (D66).
    subscribed: bool
    email: str


@router.get("", response_model=AlertSubscriptionOut)
def get_alert_subscription(access: CompanyAccessDep, user: CurrentUser, session: SessionDep, mailer: MailerDep):
    """Si quien pregunta recibe los avisos de esta empresa por correo."""
    return _out(session, access, user, mailer)


@router.put("", response_model=AlertSubscriptionOut)
def put_alert_subscription(data: AlertSubscriptionIn, access: CompanyAccessDep, user: CurrentUser,
                           session: SessionDep, mailer: MailerDep):
    """Se apunta o se borra. Solo llegan los avisos a partir de ese momento."""
    if mailer is None and data.subscribed:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_MAIL))
    alert_mail.subscribe(session, company_id=access.company_id, user_id=user.id, wanted=data.subscribed)
    return _out(session, access, user, mailer)


def _out(session, access, user, mailer) -> AlertSubscriptionOut:
    return AlertSubscriptionOut(
        available=mailer is not None and not auth.is_shared_account(get_settings(), user.email),
        subscribed=alert_mail.is_subscribed(session, company_id=access.company_id, user_id=user.id),
        email=user.email)
