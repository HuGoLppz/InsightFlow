"""Endpoints de las descargas programadas (D113): las de cada persona, y nada más."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.i18n import N_, _
from app.api.deps import CompanyAccessDep, CurrentUser, MailerDep, SessionDep
from app.core.config import get_settings
from app.schemas.scheduled_downloads import DownloadIn, DownloadOut, DownloadsOut
from app.services import auth, scheduled_downloads
from app.services.access import Permission

router = APIRouter(prefix="/companies/{company_id}/report-downloads", tags=["descargas programadas"])

NO_MAIL = N_("Esta instalación no envía correos: pide a quien la mantiene que configure el correo.")


@router.get("", response_model=DownloadsOut)
def get_downloads(access: CompanyAccessDep, user: CurrentUser, session: SessionDep,
                  mailer: MailerDep):
    return _out(session, access, user, mailer)


@router.put("/{view_id}", response_model=DownloadsOut)
def put_download(view_id: uuid.UUID, data: DownloadIn, access: CompanyAccessDep,
                 user: CurrentUser, session: SessionDep, mailer: MailerDep):
    """Programa el Excel de un informe propio o compartido, o cambia cada cuánto."""
    if mailer is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_MAIL))
    if auth.is_shared_account(get_settings(), user.email):
        raise HTTPException(status.HTTP_403_FORBIDDEN, _("La cuenta compartida no recibe correos."))
    scheduled_downloads.save(session, access=access, view_id=view_id, frequency=data.frequency)
    return _out(session, access, user, mailer)


@router.delete("/{view_id}", response_model=DownloadsOut)
def delete_download(view_id: uuid.UUID, access: CompanyAccessDep, user: CurrentUser,
                    session: SessionDep, mailer: MailerDep):
    scheduled_downloads.remove(session, access=access, view_id=view_id)
    return _out(session, access, user, mailer)


def _out(session, access, user, mailer) -> DownloadsOut:
    reason = None
    if mailer is None:
        reason = _(NO_MAIL)
    elif auth.is_shared_account(get_settings(), user.email):
        reason = _("La cuenta compartida no recibe correos.")
    elif Permission.EXPORT not in access.permissions:
        reason = _("Tu rol no permite descargar datos, así que tampoco recibirlos por correo.")
    elif access.trial_ended:
        reason = _("El periodo de prueba de esta empresa ha terminado: ya no se programan descargas.")
    items = scheduled_downloads.listing(session, access=access)
    return DownloadsOut(available=reason is None, reason=reason, email=user.email,
                        max=scheduled_downloads.MAX_PER_PERSON,
                        items=[DownloadOut.model_validate(item) for item in items])
