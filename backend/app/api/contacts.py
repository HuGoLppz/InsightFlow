"""Listas de correos de un segmento o de los clientes que se están perdiendo, para Mailchimp o
Klaviyo (IMPROVEMENTS.md, mejora 43; D107). Solo propietario y administradores."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response

from app.i18n import _
from app.api.analysis import PlaceDep, SavedDep, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import Company
from app.schemas.contacts import ContactsOut
from app.services import contacts, export
from app.services.access import Permission
from app.services.contacts import ContactFormat, Contacts

router = APIRouter(prefix="/companies/{company_id}", tags=["listas de correos"])

_FILES = {200: {"description": "El archivo", "content": {
    "text/csv": {"schema": {"type": "string", "format": "binary"}}}}}


@dataclass(frozen=True, slots=True)
class ContactList:
    """Lo común: el permiso, comprobado antes de mirar si hay una respuesta guardada."""
    access: CompanyAccessDep
    session: SessionDep

    def __post_init__(self) -> None:
        self.access.require(Permission.EXPORT_CONTACTS)

    def file(self, build, format: ContactFormat, name: str) -> Response:
        found: Contacts = or_422(build)
        company = self.session.get(Company, self.access.company_id)
        today = datetime.now(ZoneInfo(company.timezone)).date()
        filename = export.file_name([company.name, _("correos"), format.value, name, f"{today}"], "csv")
        return Response(contacts.to_csv(found, format), media_type="text/csv; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


ListDep = Annotated[ContactList, Depends()]


def _segment(currency: str, date_from: date, date_to: date, place: PlaceDep,
             segment: Annotated[int | None, Query(ge=1)] = None) -> dict:
    return {"currency": currency, "date_from": date_from, "date_to": date_to, "place": place,
            "segment": segment}


SegmentDep = Annotated[dict, Depends(_segment)]


@router.get("/segments/contacts", response_model=ContactsOut)
def count_segment_contacts(ask: ListDep, segment: SegmentDep, saved: SavedDep):
    """Cuántos clientes de un segmento tienen correo; sin `segment`, de todos los del RFM."""
    return saved.respond(lambda: ContactsOut.model_validate(
        contacts.of_segment(ask.session, access=ask.access, **segment)))


@router.get("/segments/contacts/export", response_class=Response, responses=_FILES)
def export_segment_contacts(ask: ListDep, segment: SegmentDep,
                            format: ContactFormat = ContactFormat.MAILCHIMP):
    """Sus correos, uno por cliente, en el CSV que importa Mailchimp o Klaviyo."""
    number = segment["segment"]
    return ask.file(lambda: contacts.of_segment(ask.session, access=ask.access, **segment), format,
                    _("clientes") if number is None else _("segmento {number}", number=number))


@router.get("/customers/lapsing/contacts", response_model=ContactsOut)
def count_lapsing_contacts(currency: str, ask: ListDep, place: PlaceDep, saved: SavedDep):
    """Cuántos de los clientes que se están perdiendo tienen correo."""
    return saved.respond(lambda: ContactsOut.model_validate(
        contacts.of_lapsing(ask.session, access=ask.access, currency=currency, place=place)))


@router.get("/customers/lapsing/contacts/export", response_class=Response, responses=_FILES)
def export_lapsing_contacts(currency: str, ask: ListDep, place: PlaceDep,
                            format: ContactFormat = ContactFormat.MAILCHIMP):
    """Sus correos, uno por cliente, en el CSV que importa Mailchimp o Klaviyo."""
    return ask.file(lambda: contacts.of_lapsing(ask.session, access=ask.access, currency=currency,
                                                place=place), format, _("se estan perdiendo"))
