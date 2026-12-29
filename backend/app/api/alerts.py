"""Los avisos de una empresa (D111)."""

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.alerts import AlertList, AlertOut, AlertsRead
from app.services import alerts

router = APIRouter(prefix="/companies/{company_id}/alerts", tags=["avisos"])


def alert_out(alert: alerts.Listed) -> AlertOut:
    return AlertOut(id=alert.id, kind=alert.kind, currency=alert.currency, period=alert.period,
                    created_at=alert.created_at, read=alert.read, **alert.data)


@router.get("", response_model=AlertList)
def list_alerts(access: CompanyAccessDep, session: SessionDep):
    """Los avisos en pie, lo más reciente primero, y cuántos no has leído. Cualquier miembro."""
    items = [alert_out(a) for a in alerts.list_alerts(session, access=access)]
    return AlertList(items=items, unread=sum(not item.read for item in items))


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def read_alerts(data: AlertsRead, access: CompanyAccessDep, session: SessionDep):
    """Apunta que has visto esos avisos. Es de cada persona."""
    alerts.mark_read(session, access=access, ids=data.ids)
