"""Notas en los gráficos (D104): explican un día o un periodo y no cambian ninguna cifra.

Las ven todos los miembros; las escriben el propietario, los administradores y los analistas.
Cada uno cambia las suyas, y el propietario y los administradores, todas.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import ChartNote, User
from app.services import activity
from app.services.activity import Action
from app.services.access import AccessDenied, CompanyAccess, Permission
from app.services.errors import Conflict, NotFound

MAX_PER_COMPANY = 1000
NOT_FOUND = N_("no existe esa nota en esta empresa")


@dataclass(frozen=True, slots=True)
class Note:
    id: uuid.UUID
    date_from: date
    date_to: date
    text: str
    author_name: str | None     # None si quien la escribió ya no tiene cuenta.
    can_edit: bool


def list_notes(session: Session, *, access: CompanyAccess, date_from: date | None = None,
               date_to: date | None = None) -> list[Note]:
    """Las que tocan el periodo (sin fechas, todas), de la más antigua a la más reciente."""
    access.require(Permission.VIEW)
    query = _query(access)
    if date_from is not None:
        query = query.where(ChartNote.date_to >= date_from)
    if date_to is not None:
        query = query.where(ChartNote.date_from <= date_to)
    rows = session.execute(query.order_by(ChartNote.date_from, ChartNote.date_to, ChartNote.id))
    return [_note(access, *row) for row in rows]


def create(session: Session, *, access: CompanyAccess, date_from: date, date_to: date, text: str) -> Note:
    access.require(Permission.WRITE_NOTES)
    _check_dates(date_from, date_to)
    count = session.scalar(select(func.count()).select_from(ChartNote)
                           .where(ChartNote.company_id == access.company_id))
    if count >= MAX_PER_COMPANY:
        raise Conflict(_("La empresa ya tiene {max} notas: borra alguna para escribir otra.",
                       max=MAX_PER_COMPANY))
    note = ChartNote(company_id=access.company_id, author_id=access.user_id,
                     date_from=date_from, date_to=date_to, text=text)
    session.add(note)
    session.flush()
    _record(session, access, Action.NOTE_CREATED, note)
    created = _get(session, access, note.id)
    session.commit()
    return created


def update(session: Session, *, access: CompanyAccess, note_id: uuid.UUID,
           date_from: date, date_to: date, text: str) -> Note:
    note = _editable(session, access, note_id)
    _check_dates(date_from, date_to)
    if (note.date_from, note.date_to, note.text) != (date_from, date_to, text):
        note.date_from, note.date_to, note.text = date_from, date_to, text
        _record(session, access, Action.NOTE_CHANGED, note)
    session.flush()
    changed = _get(session, access, note_id)
    session.commit()
    return changed


def delete(session: Session, *, access: CompanyAccess, note_id: uuid.UUID) -> None:
    note = _editable(session, access, note_id)
    session.delete(note)
    _record(session, access, Action.NOTE_DELETED, note)
    session.commit()


def _record(session: Session, access: CompanyAccess, action: Action, note: ChartNote) -> None:
    # Las fechas, no el texto: podría nombrar a alguien.
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action,
                    detail=f"{note.date_from.isoformat()}/{note.date_to.isoformat()}")


def _check_dates(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise ValueError(_("la fecha final de la nota es anterior a la inicial"))


def _can_edit(access: CompanyAccess, author_id: uuid.UUID | None) -> bool:
    if Permission.WRITE_NOTES not in access.permissions:
        return False
    return author_id == access.user_id or Permission.MANAGE_COMPANY in access.permissions


def _editable(session: Session, access: CompanyAccess, note_id: uuid.UUID) -> ChartNote:
    access.require(Permission.WRITE_NOTES)
    note = session.scalar(select(ChartNote).where(
        ChartNote.company_id == access.company_id, ChartNote.id == note_id))
    if note is None:
        raise NotFound(_(NOT_FOUND))
    if not _can_edit(access, note.author_id):
        raise AccessDenied(_("solo quien escribió la nota, el propietario o un administrador pueden cambiarla"))
    return note


def _query(access: CompanyAccess):
    return (select(ChartNote, User.display_name).outerjoin(User, User.id == ChartNote.author_id)
            .where(ChartNote.company_id == access.company_id))


def _get(session: Session, access: CompanyAccess, note_id: uuid.UUID) -> Note:
    return _note(access, *session.execute(_query(access).where(ChartNote.id == note_id)).one())


def _note(access: CompanyAccess, note: ChartNote, author_name: str | None) -> Note:
    return Note(note.id, note.date_from, note.date_to, note.text, author_name,
                _can_edit(access, note.author_id))
