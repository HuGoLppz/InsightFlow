"""El registro de actividad de una empresa (D116). Solo se lee."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.activity import ActivityPage
from app.services import activity

router = APIRouter(prefix="/companies/{company_id}/activity", tags=["actividad"])


@router.get("", response_model=ActivityPage)
def list_activity(access: CompanyAccessDep, session: SessionDep, kind: str | None = None,
                  limit: Annotated[int, Query(ge=1, le=200)] = 50, cursor: str | None = None):
    """Quién hizo qué, lo más reciente primero. `kind`: company, member, profile, import,
    api_key, report, view, note o merge."""
    page = or_422(lambda: activity.list_entries(session, access=access, kind=kind, limit=limit,
                                                after=cursor))
    return ActivityPage(items=page.items, next_cursor=page.next_cursor)
