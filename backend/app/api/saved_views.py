"""Endpoints de las vistas guardadas (D103)."""

import uuid

from fastapi import APIRouter, status

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.saved_views import SavedViewChange, SavedViewIn, SavedViewOut
from app.services import saved_views

router = APIRouter(prefix="/companies/{company_id}/saved-views", tags=["vistas guardadas"])


@router.get("", response_model=list[SavedViewOut])
def list_views(access: CompanyAccessDep, session: SessionDep):
    """Las propias y las que otras personas de la empresa han compartido."""
    return saved_views.list_views(session, access=access)


@router.post("", response_model=SavedViewOut, status_code=status.HTTP_201_CREATED)
def post_view(data: SavedViewIn, access: CompanyAccessDep, session: SessionDep):
    return or_422(lambda: saved_views.create(session, access=access, name=data.name, screen=data.screen,
                                             params=data.params, shared=data.shared))


@router.patch("/{view_id}", response_model=SavedViewOut)
def patch_view(view_id: uuid.UUID, data: SavedViewChange, access: CompanyAccessDep, session: SessionDep):
    return or_422(lambda: saved_views.update(session, access=access, view_id=view_id, name=data.name,
                                             shared=data.shared, params=data.params))


@router.delete("/{view_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_view(view_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    saved_views.delete(session, access=access, view_id=view_id)
