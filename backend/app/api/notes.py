"""Endpoints de las notas de los gráficos (D104)."""

import uuid
from datetime import date

from fastapi import APIRouter, status

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.notes import NoteIn, NoteOut
from app.services import notes

router = APIRouter(prefix="/companies/{company_id}/notes", tags=["notas"])


@router.get("", response_model=list[NoteOut])
def list_notes(access: CompanyAccessDep, session: SessionDep, date_from: date | None = None,
               date_to: date | None = None):
    """Las notas que tocan el periodo (sin fechas, todas)."""
    return notes.list_notes(session, access=access, date_from=date_from, date_to=date_to)


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def post_note(data: NoteIn, access: CompanyAccessDep, session: SessionDep):
    return or_422(lambda: notes.create(session, access=access, date_from=data.date_from,
                                       date_to=data.date_to, text=data.text))


@router.put("/{note_id}", response_model=NoteOut)
def put_note(note_id: uuid.UUID, data: NoteIn, access: CompanyAccessDep, session: SessionDep):
    return or_422(lambda: notes.update(session, access=access, note_id=note_id, date_from=data.date_from,
                                       date_to=data.date_to, text=data.text))


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    notes.delete(session, access=access, note_id=note_id)
