"""Aplicación FastAPI de InsightFlow.

Desde backend/, con el entorno activado:

    uvicorn app.main:app --reload

La documentación interactiva queda en http://127.0.0.1:8000/docs.
"""

from fastapi import FastAPI

from app.api import companies, health


def create_app() -> FastAPI:
    app = FastAPI(
        title="InsightFlow",
        version="0.1.0",
        description="Importación y análisis de ventas por empresa.",
    )
    app.include_router(health.router)
    app.include_router(companies.router)
    return app


app = create_app()
