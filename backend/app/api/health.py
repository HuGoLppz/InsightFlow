"""Estado del servicio."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.deps import SessionDep
from app.services.imports.queue import queue_stats

router = APIRouter(tags=["estado"])


@router.get("/health")
def health(session: SessionDep):
    """La base de datos responde, y cómo va la cola de importaciones (tarea E1).

    `queue.stalled` > 0 o un `oldest_queued_seconds` que crece indican que no hay
    trabajadores o que no dan abasto. Solo recuentos: no revela datos de ninguna empresa.
    """
    try:
        session.execute(text("SELECT 1"))
        queue = queue_stats(session)
    except OperationalError:
        return JSONResponse({"status": "error", "database": "error"}, status_code=503)
    return {"status": "ok", "database": "ok",
            "queue": {"queued": queue.queued, "processing": queue.processing,
                      "stalled": queue.stalled,
                      "oldest_queued_seconds": queue.oldest_queued_seconds,
                      "pending_purge": queue.pending_purge}}
