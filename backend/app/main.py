"""Aplicación FastAPI de InsightFlow.

Desde backend/, con el entorno activado:

    uvicorn app.main:app --reload

La documentación interactiva queda en http://127.0.0.1:8000/docs.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api import companies, health, profiles
from app.services.access import AccessDenied
from app.services.errors import Conflict, NotFound

# Errores del servicio y la respuesta HTTP que les corresponde (app/services/errors.py).
SERVICE_ERRORS = {
    AccessDenied: status.HTTP_403_FORBIDDEN,
    NotFound: status.HTTP_404_NOT_FOUND,
    Conflict: status.HTTP_409_CONFLICT,
}


def create_app() -> FastAPI:
    app = FastAPI(
        title="InsightFlow",
        version="0.1.0",
        description="Importación y análisis de ventas por empresa.",
    )
    app.include_router(health.router)
    app.include_router(companies.router)
    app.include_router(profiles.router)
    for error, status_code in SERVICE_ERRORS.items():
        app.add_exception_handler(error, _responds_with(status_code))
    return app


def _responds_with(status_code: int):
    def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=status_code)
    return handler


app = create_app()
