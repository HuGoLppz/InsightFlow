"""Listas de correos para Mailchimp o Klaviyo (D107).

El correo de un cliente es un dato personal: solo lo descargan el propietario y los
administradores, nunca sale en una lista de la pantalla ni se guarda con las respuestas de los
análisis. De un cliente con varios vale el de su compra más reciente que lo traiga, y un correo
que comparten varios clientes sale una vez.

Sin conexión con esos servicios: es un archivo que la persona sube donde quiera. Lleva solo la
columna del correo, con el nombre que cada uno reconoce al importar.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sqlalchemy import any_, cast, literal
from sqlalchemy.dialects.postgresql import ARRAY, distinct_on
from sqlalchemy.orm import Session
from sqlalchemy.types import Text

from app.models import SalesLine
from app.services import lapsing, segmentation
from app.services.access import CompanyAccess, Permission
from app.services.export import MAX_ROWS
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines


class ContactFormat(StrEnum):
    MAILCHIMP = "mailchimp"
    KLAVIYO = "klaviyo"

    @property
    def header(self) -> str:
        """El nombre de la columna del correo en los archivos que importa cada uno."""
        return {ContactFormat.MAILCHIMP: "Email Address",           # i18n: no (cabecera de Mailchimp)
                ContactFormat.KLAVIYO: "Email"}[self]                # i18n: no


@dataclass(frozen=True, slots=True)
class Contacts:
    customers: int                  # Los de la lista, tengan o no correo.
    with_email: int
    emails: list[str]               # Sin repetir, por orden alfabético.

    @property
    def without_email(self) -> int:
        return self.customers - self.with_email

    @property
    def addresses(self) -> int:
        """Cuántos correos lleva el archivo: menos que clientes si varios comparten uno."""
        return len(self.emails)


def of_segment(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
               date_to: date, segment: int | None = None, place: Place = EVERYWHERE) -> Contacts:
    """Los correos de los clientes de un segmento, o de todos los del RFM si no se dice cuál."""
    access.require(Permission.EXPORT_CONTACTS)
    page = segmentation.segment_customers(
        session, access=access, currency=currency, date_from=date_from, date_to=date_to,
        segment=segment, place=place, limit=MAX_ROWS)
    return _of_customers(session, access, [c.customer_ref for c in page.items])


def of_lapsing(session: Session, *, access: CompanyAccess, currency: str,
               place: Place = EVERYWHERE) -> Contacts:
    """Los correos de los clientes que se están perdiendo (D76)."""
    access.require(Permission.EXPORT_CONTACTS)
    page = lapsing.customers(session, access=access, currency=currency, place=place,
                             limit=MAX_ROWS)
    return _of_customers(session, access, [c.customer_ref for c in page.items])


def to_csv(contacts: Contacts, format: ContactFormat) -> bytes:
    """Un correo por línea, con comas y UTF-8. Sin el apóstrofo contra fórmulas de las demás
    descargas: estropearía el correo, y ninguno empieza por un signo (`parse_email`)."""
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow([format.header])
    writer.writerows([email] for email in contacts.emails)
    return out.getvalue().encode("utf-8")


def _of_customers(session: Session, access: CompanyAccess, refs: Collection[str]) -> Contacts:
    if not refs:
        return Contacts(0, 0, [])
    # En cualquier fecha, moneda y lugar: el correo es del cliente, no de esas ventas.
    found = session.execute(
        counted_sales_lines(access)
        .where(SalesLine.customer_email.is_not(None),
               SalesLine.customer_ref == any_(cast(literal(list(refs), ARRAY(Text)), ARRAY(Text))))
        .with_only_columns(SalesLine.customer_ref, SalesLine.customer_email)
        .ext(distinct_on(SalesLine.customer_ref))
        .order_by(SalesLine.customer_ref, SalesLine.transaction_date.desc(),
                  SalesLine.id.desc())).all()
    return Contacts(len(refs), len(found), sorted({email for _, email in found}))
