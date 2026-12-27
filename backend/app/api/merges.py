"""Endpoints de los clientes y productos repetidos (D118)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import CodeKind
from app.schemas.merges import (DismissalIn, MatchesOut, MergeGroupOut, MergeIn, MergeOut,
                                MergePage)
from app.services import matches, merges

router = APIRouter(prefix="/companies/{company_id}/merges", tags=["repetidos"])


@router.get("", response_model=MergePage)
def list_merges(kind: CodeKind, access: CompanyAccessDep, session: SessionDep,
                limit: Annotated[int, Query(ge=1, le=200)] = 20, cursor: str | None = None):
    """Los códigos unidos a otro, lo último primero."""
    page = or_422(lambda: merges.list_merges(session, access=access, kind=kind, limit=limit,
                                             after=cursor))
    return MergePage(items=page.items, next_cursor=page.next_cursor)


@router.post("", response_model=MergeOut, status_code=status.HTTP_201_CREATED)
def post_merge(data: MergeIn, access: CompanyAccessDep, session: SessionDep):
    """`code` pasa a contar como `main_code` en todos los análisis. No cambia ninguna línea."""
    return merges.merge(session, access=access, kind=data.kind, code=data.code, main=data.main_code)


@router.get("/group", response_model=MergeGroupOut)
def get_group(kind: CodeKind, code: Annotated[str, Query(min_length=1)], access: CompanyAccessDep,
              session: SessionDep):
    """Qué códigos reúne un cliente o un producto, y cuál es el principal."""
    return merges.group(session, access=access, kind=kind, code=code)


@router.get("/suggestions", response_model=MatchesOut)
def get_suggestions(kind: CodeKind, access: CompanyAccessDep, session: SessionDep):
    """Los que quizá estén repetidos, con sus ventas. Nada se une solo."""
    return matches.suggestions(session, access=access, kind=kind)


@router.post("/dismissals", status_code=status.HTTP_204_NO_CONTENT)
def post_dismissal(data: DismissalIn, access: CompanyAccessDep, session: SessionDep):
    """Dos parecidos que no son lo mismo: no se vuelven a sugerir."""
    or_422(lambda: merges.dismiss(session, access=access, kind=data.kind, code=data.code,
                                  other=data.other_code))


@router.delete("/{merge_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_merge(merge_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Separa un código: las cifras quedan como si no se hubiera unido."""
    merges.undo(session, access=access, merge_id=merge_id)
