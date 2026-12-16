"""Estado del servicio."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.deps import SessionDep

router = APIRouter(tags=["estado"])


@router.get("/health")
def health(session: SessionDep):
    try:
        session.execute(text("SELECT 1"))
    except OperationalError:
        return JSONResponse({"status": "error", "database": "error"}, status_code=503)
    return {"status": "ok", "database": "ok"}
