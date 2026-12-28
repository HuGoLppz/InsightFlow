"""Descargas programadas (D113): el Excel de un informe a medida, por correo, cada semana o mes.

Las reglas del envío son las del informe por correo (D90, `report_mail`): el periodo completo
en la zona de la empresa, esperar a los datos, una sola vez y reintentar si el correo falla.
El periodo guardado en el informe se cuenta hasta el final de la semana o el mes que se envía.

Solo a la dirección de la propia persona, y solo mientras sea miembro, pueda exportar y vea el
informe. El trabajador usa el rol propietario: aquí el filtro por empresa lo pone el código.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app import i18n
from app.i18n import N_, _
from app.core.config import Settings
from app.models import (Company, CompanyMembership, ReportDownload, ReportFrequency, SavedView,
                        User, ViewScreen)
from app.services import activity, auth, custom_reports, indicators, report_files, report_mail
from app.services.access import AccessDenied, CompanyAccess, Permission, require_access
from app.services.activity import Action
from app.services.analysis import months_before
from app.services.compare import Compare
from app.services.errors import Conflict, NotFound
from app.services.export import MEDIA_TYPES, ExportFormat
from app.services.indicators import Comparison
from app.services.mail import Attachment, Mail, Mailer, MailError
from app.services.places import Place

logger = logging.getLogger("insightflow.reports")

MAX_PER_PERSON = 10
MAX_ATTACHMENT = 5 * 1024 * 1024
NOT_FOUND = N_("no existe ese informe en esta empresa")

# Cómo se llama cada filtro en la dirección de la página y en el análisis.
_PLACE = {"pais": "country", "region": "region", "tienda": "store", "canal": "channel",
          "vendedor": "seller", "proveedor": "supplier", "marca": "brand", "pago": "payment_method"}


@dataclass(frozen=True, slots=True)
class Scheduled:
    view_id: uuid.UUID
    frequency: ReportFrequency
    has_customers: bool         # El Excel llevará identificadores de clientes: se avisa.


def listing(session: Session, *, access: CompanyAccess) -> list[Scheduled]:
    """Las de quien pregunta."""
    access.require(Permission.VIEW)
    rows = session.execute(
        select(ReportDownload.view_id, ReportDownload.frequency, SavedView.params)
        .join(SavedView, SavedView.id == ReportDownload.view_id)
        .where(ReportDownload.company_id == access.company_id,
               ReportDownload.user_id == access.user_id)
        .order_by(func.lower(SavedView.name), SavedView.id))
    return [Scheduled(row.view_id, row.frequency,
                      "customer" in row.params.get("agrupar", "").split(",")) for row in rows]


def save(session: Session, *, access: CompanyAccess, view_id: uuid.UUID,
         frequency: ReportFrequency) -> None:
    """Programa o cambia la frecuencia de un informe propio o compartido."""
    access.require(Permission.EXPORT)
    access.require_trial(_("el periodo de prueba de esta empresa ha terminado: ya no permite "
                           "programar descargas"))
    name = _visible_name(session, access, view_id)
    # Con la pertenencia bloqueada, dos peticiones a la vez no pasan del límite.
    session.execute(select(CompanyMembership.user_id).where(
        CompanyMembership.company_id == access.company_id,
        CompanyMembership.user_id == access.user_id).with_for_update())
    current = session.get(ReportDownload, (view_id, access.user_id))
    if current is None:
        count = session.scalar(select(func.count()).select_from(ReportDownload).where(
            ReportDownload.company_id == access.company_id,
            ReportDownload.user_id == access.user_id))
        if count >= MAX_PER_PERSON:
            raise Conflict(_("Ya recibes {max} informes por correo: deja de recibir "
                         "alguno para añadir otro.", max=MAX_PER_PERSON))
        session.add(ReportDownload(view_id=view_id, user_id=access.user_id,
                                   company_id=access.company_id, frequency=frequency,
                                   token=secrets.token_urlsafe(32)))
    elif current.frequency is frequency:
        return
    else:
        current.frequency, current.sent_through = frequency, None
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.DOWNLOAD_SCHEDULED, target=name, detail=frequency.value)
    session.commit()


def remove(session: Session, *, access: CompanyAccess, view_id: uuid.UUID) -> None:
    """Deja de recibirlo. También quien ya no puede exportar."""
    access.require(Permission.VIEW)
    current = session.get(ReportDownload, (view_id, access.user_id))
    if current is None or current.company_id != access.company_id:
        raise NotFound(_(NOT_FOUND))
    name = session.scalar(select(SavedView.name).where(SavedView.id == view_id))
    session.delete(current)
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.DOWNLOAD_CANCELLED, target=name)
    session.commit()


def drop_others(session: Session, view: SavedView) -> None:
    """Al dejar de compartir un informe, solo lo sigue recibiendo quien lo guardó."""
    session.execute(delete(ReportDownload).where(
        ReportDownload.view_id == view.id, ReportDownload.user_id != view.user_id))


def by_token(session: Session, token: str) -> tuple[str, ReportFrequency, str]:
    """La empresa, la frecuencia y el informe de un enlace de baja, sin cambiar nada."""
    row = session.execute(
        select(Company.name, ReportDownload.frequency, SavedView.name.label("report"))
        .join(Company, Company.id == ReportDownload.company_id)
        .join(SavedView, SavedView.id == ReportDownload.view_id)
        .where(ReportDownload.token == token)).first()
    if row is None:
        raise report_mail.UnsubscribeLinkInvalid
    return row.name, row.frequency, row.report


def unsubscribe(session: Session, token: str) -> None:
    removed = session.execute(
        delete(ReportDownload).where(ReportDownload.token == token)
        .returning(ReportDownload.company_id, ReportDownload.user_id, ReportDownload.view_id)).first()
    if removed is None:
        raise report_mail.UnsubscribeLinkInvalid
    activity.record(session, company_id=removed.company_id, user_id=removed.user_id,
                    action=Action.DOWNLOAD_CANCELLED,
                    target=session.scalar(select(SavedView.name)
                                          .where(SavedView.id == removed.view_id)))
    session.commit()


def _visible_name(session: Session, access: CompanyAccess, view_id: uuid.UUID) -> str:
    name = session.scalar(select(SavedView.name).where(
        SavedView.company_id == access.company_id, SavedView.id == view_id,
        SavedView.screen == ViewScreen.REPORT,
        or_(SavedView.user_id == access.user_id, SavedView.shared)))
    if name is None:
        raise NotFound(_(NOT_FOUND))
    return name


# --- El envío ----------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Pending:
    view_id: uuid.UUID
    user_id: uuid.UUID
    company_id: uuid.UUID
    frequency: ReportFrequency
    token: str
    sent_through: date | None
    email: str
    language: str
    company: str
    timezone: str
    week_start: int
    year_start: int
    name: str
    params: dict


def send_due(session: Session, *, mailer: Mailer, settings: Settings, now: datetime) -> int:
    """Envía las que toquen ahora. Devuelve cuántas."""
    rows = session.execute(
        select(ReportDownload.view_id, ReportDownload.user_id, ReportDownload.company_id,
               ReportDownload.frequency, ReportDownload.token, ReportDownload.sent_through,
               User.email, User.language, Company.name, Company.timezone, Company.week_start,
               Company.year_start_month, SavedView.name, SavedView.params)
        .join(User, User.id == ReportDownload.user_id)
        .join(Company, Company.id == ReportDownload.company_id)
        .join(SavedView, (SavedView.id == ReportDownload.view_id)
              & (SavedView.company_id == ReportDownload.company_id)
              & or_(SavedView.user_id == ReportDownload.user_id, SavedView.shared))
        .where(Company.delete_after.is_(None))).all()
    return sum(_send_one(session, _Pending(*row), mailer, settings, now) for row in rows)


def _send_one(session: Session, pending: _Pending, mailer: Mailer, settings: Settings,
              now: datetime) -> bool:
    local = now.astimezone(ZoneInfo(pending.timezone))
    start, end = report_mail.last_period(pending.frequency, local.date(), pending.week_start)
    if (pending.sent_through is not None and pending.sent_through >= end
            or local.hour < report_mail.SEND_HOUR
            or auth.is_shared_account(settings, pending.email)):
        return False
    mine = ((ReportDownload.view_id == pending.view_id)
            & (ReportDownload.user_id == pending.user_id))
    claim = (update(ReportDownload)
             .where(mine, ReportDownload.frequency == pending.frequency,
                    or_(ReportDownload.sent_through.is_(None), ReportDownload.sent_through < end))
             .values(sent_through=end).returning(ReportDownload.user_id))
    try:
        access = require_access(session, user_id=pending.user_id, company_id=pending.company_id,
                                now=now)
        if Permission.EXPORT not in access.permissions:
            return False
        with i18n.use(pending.language):        # El de quien lo recibe (D119).
            mail = _mail(session, access, pending, settings, start, end, local.date())
    except AccessDenied as exc:
        logger.warning("No se puede preparar una descarga programada: %s", exc)
        return False
    except ValueError as exc:
        # Un informe que no se puede calcular (ya no hay costes, tarda demasiado) no se vuelve a
        # intentar hasta el periodo siguiente.
        logger.warning("No se puede calcular una descarga programada: %s", exc)
        session.execute(claim)
        session.commit()
        return False
    if mail is None:
        return False

    claimed = session.scalar(claim)
    session.commit()
    if claimed is None:         # La ha cogido otro trabajador, o se ha borrado.
        return False
    try:
        mailer.send(mail)
    except MailError as exc:
        session.execute(update(ReportDownload).where(mine, ReportDownload.sent_through == end)
                        .values(sent_through=pending.sent_through))
        session.commit()
        logger.warning("No se ha podido enviar una descarga programada; se reintentará: %s", exc)
        return False
    return True


def resolve_period(params: dict, anchor: date, first_day: date,
                   year_start: int) -> tuple[date, date]:
    """El periodo guardado en el informe, contado hasta `anchor`, el último día de la semana o
    el mes que se envía. Unas fechas elegidas no cambian."""
    if "desde" in params and "hasta" in params:
        return date.fromisoformat(params["desde"]), date.fromisoformat(params["hasta"])
    preset = params.get("periodo", "last12m")
    if preset == "last30":
        return anchor - timedelta(days=29), anchor
    if preset in ("last3m", "last12m"):
        return months_before(anchor, 3 if preset == "last3m" else 12) + timedelta(days=1), anchor
    if preset == "all":
        return min(first_day, anchor), anchor
    if preset == "thisMonth":
        return anchor.replace(day=1), anchor
    if preset == "lastMonth":
        # Si lo que se envía acaba un mes, «el mes pasado» es ese.
        end = (anchor + timedelta(days=1)).replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    year = anchor.year if anchor.month >= year_start else anchor.year - 1
    return date(year, year_start, 1), anchor


def _compare(params: dict) -> Compare | None:
    """Con qué compara el informe guardado (D120): «anterior» y «anual» siguen al periodo."""
    kind = {"anterior": Comparison.PREVIOUS, "anual": Comparison.YEAR,
            "fechas": Comparison.CUSTOM}.get(params.get("comparar"))
    if kind is not Comparison.CUSTOM:
        return Compare(kind) if kind else None
    if "comparar_desde" not in params or "comparar_hasta" not in params:
        return None
    return Compare(kind, date.fromisoformat(params["comparar_desde"]),
                   date.fromisoformat(params["comparar_hasta"]))


def _mail(session: Session, access: CompanyAccess, pending: _Pending, settings: Settings,
          start: date, end: date, today: date) -> Mail | None:
    """El correo del periodo, o None si aún no toca o no tiene ventas."""
    coverage = indicators.coverage(session, access=access)
    if coverage.last_day is None or (coverage.last_day < end
                                     and today <= end + report_mail.GRACE[pending.frequency]):
        return None
    if not indicators.summary(session, access=access, date_from=start,
                              date_to=end).current.by_currency:
        return None
    params = pending.params
    sort, _dot, direction = params.get("orden", "").partition(".")
    definition = custom_reports.Definition(
        tuple(params["agrupar"].split(",")), tuple(params["columnas"].split(",")), sort or None,
        direction or None, int(params["filas"]) if "filas" in params else None)
    place = Place(**{field: params[key] for key, field in _PLACE.items() if key in params})
    date_from, date_to = resolve_period(params, end, coverage.first_day, pending.year_start)
    report = custom_reports.run(session, access=access, definition=definition,
                                date_from=date_from, date_to=date_to, place=place, page_size=None,
                                compare=_compare(params))

    company, name = " ".join(pending.company.split()), " ".join(pending.name.split())
    content = report_files.content(
        report, ExportFormat.XLSX, company=company, timezone=pending.timezone, name=name,
        place=place, now=datetime.now(ZoneInfo(pending.timezone)))
    period = (i18n.month(end) if pending.frequency is ReportFrequency.MONTHLY
              else _("semana del {start} al {end}", start=i18n.day(start), end=i18n.day(end)))
    site = settings.app_url.rstrip("/")
    title = _("{company}: {name}", company=company, name=name)
    parts = [title,
             _("El informe va del {start} al {end}.", start=i18n.day(date_from), end=i18n.day(date_to))]
    if report.comparison and report.comparison.date_from:
        parts.append(_("Se compara con el periodo del {start} al {end}.",
                       start=i18n.day(report.comparison.date_from),
                       end=i18n.day(report.comparison.date_to)))
    if coverage.last_day < end:
        parts.append(_("Datos hasta el {day}: el periodo está incompleto.",
                       day=i18n.day(coverage.last_day)))
    attachments: tuple[Attachment, ...] = ()
    if len(content) > MAX_ATTACHMENT:
        parts.append(_("El archivo pesa demasiado para ir en el correo: descárgalo desde la pantalla."))
    else:
        parts.append(_("El Excel va adjunto."))
        attachments = (Attachment(
            report_files.filename(report, ExportFormat.XLSX, company=company, name=name), content,
            MEDIA_TYPES[ExportFormat.XLSX]),)
    parts += [_("Ver el informe (hay que entrar en InsightFlow):\n{link}",
                link=f"{site}/empresas/{pending.company_id}/informes?vista={pending.view_id}"),
              _("Para dejar de recibir este correo:\n{link}",
                link=f"{site}/baja-informe#{pending.token}")]
    return Mail(to=pending.email, subject=f"{title}, {period}",
                text="\n\n".join(parts) + "\n", attachments=attachments)
