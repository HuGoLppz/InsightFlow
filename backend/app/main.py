"""Aplicación FastAPI de InsightFlow.

Desde backend/, con el entorno activado:

    uvicorn app.main:app --reload

La documentación interactiva queda en http://127.0.0.1:8000/docs.
"""

import logging
from contextlib import asynccontextmanager

import anyio.to_thread
import psycopg
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.api import (activity, alert_mail, alerts, api_keys, assistant_keys, auth, benchmark, companies, company_deletions, connections, contacts, custom_reports, customer_erasure, customer_names, customers, data_download, exports, geography,
                     health, imports, indicators, invitations, mcp, members, merges, new_customers, notes, origins, product_insights,
                     products, profiles, reconciliation, report_mail, returns, rfm, sales_times, saved_views, scheduled_downloads, search, stock,
                     segments, targets, taxes, today)
from app import i18n
from app.api.language import LanguageMiddleware
from app.api.limits import BodySizeLimitMiddleware, NoStoreMiddleware
from app.api.login_throttle import LoginThrottle, TooManyLogins
from app.api.observability import RequestLogMiddleware
from app.api.validation import validation_error_response
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.i18n import _
from app.services.access import AccessDenied
from app.services.error_mail import reporter_from_settings
from app.services.errors import Conflict, NotFound
from app.services.imports.persistence import MAX_FILE_BYTES, FileAlreadyImported, ImportRejected
from app.services.imports.queue import TooManyImports
from app.services.imports.source import SourceFormatError
from app.services.pagination import InvalidCursor

logger = logging.getLogger(__name__)

# Errores del servicio y la respuesta HTTP que les corresponde (app/services/errors.py).
SERVICE_ERRORS = {
    AccessDenied: status.HTTP_403_FORBIDDEN,
    NotFound: status.HTTP_404_NOT_FOUND,
    Conflict: status.HTTP_409_CONFLICT,
    # Un límite superado o un archivo sin filas válidas (D16, D17).
    ImportRejected: status.HTTP_422_UNPROCESSABLE_CONTENT,
    # La empresa tiene demasiadas importaciones sin terminar de procesar (D25).
    TooManyImports: status.HTTP_429_TOO_MANY_REQUESTS,
    InvalidCursor: status.HTTP_422_UNPROCESSABLE_CONTENT,
    # Un archivo que no se puede leer al inspeccionarlo (T36).
    SourceFormatError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}

# Ninguna petición puede superar el tamaño máximo de un archivo (D16) más este
# margen para el resto del formulario (tarea E8).
BODY_MARGIN_BYTES = 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Los endpoints son síncronos (T10): cada petición ocupa un hilo mientras dura.
    # 40 por defecto; API_THREADS en .env (tarea E8).
    settings = get_settings()
    anyio.to_thread.current_default_thread_limiter().total_tokens = settings.api_threads
    if not settings.cookie_secure:
        logger.warning("COOKIE_SECURE está desactivado: la cookie de sesión también viaja sin "
                       "HTTPS. Es lo normal en local; al publicar la aplicación, ponlo en true.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, fmt=settings.log_format)
    app = FastAPI(
        title="InsightFlow",
        version="0.1.0",
        description="Importación y análisis de ventas por empresa.",
        lifespan=lifespan,
    )
    app.state.login_throttle = LoginThrottle(settings.login_max_failures_per_ip)
    app.state.signup_throttle = LoginThrottle(settings.signup_max_per_ip, window_s=60 * 60)
    app.state.example_companies = LoginThrottle(10, window_s=60 * 60)     # D92.
    app.state.trial_invitations = LoginThrottle(invitations.TRIAL_INVITATIONS_PER_DAY,
                                                window_s=24 * 60 * 60)
    app.state.assistant_throttle = LoginThrottle(mcp.REQUESTS_PER_MINUTE, window_s=60)     # D109.
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(companies.router)
    app.include_router(company_deletions.router)
    app.include_router(members.router)
    app.include_router(invitations.router)
    app.include_router(profiles.router)
    app.include_router(imports.router)
    app.include_router(api_keys.router)
    app.include_router(assistant_keys.router)
    app.include_router(connections.router)
    app.include_router(mcp.router)
    app.include_router(indicators.router)
    app.include_router(rfm.router)
    app.include_router(segments.router)
    app.include_router(geography.router)
    app.include_router(geography.regions_router)
    app.include_router(origins.router)
    app.include_router(products.router)
    app.include_router(products.categories_router)
    app.include_router(products.models_router)
    app.include_router(product_insights.router)
    app.include_router(returns.router)
    app.include_router(taxes.router)
    app.include_router(contacts.router)
    app.include_router(new_customers.router)
    app.include_router(new_customers.cohorts_router)
    app.include_router(customers.router)
    app.include_router(customer_names.router)
    app.include_router(customer_erasure.router)
    app.include_router(exports.router)
    app.include_router(data_download.router)
    app.include_router(search.router)
    app.include_router(targets.router)
    app.include_router(today.router)
    app.include_router(saved_views.router)
    app.include_router(custom_reports.router)
    app.include_router(scheduled_downloads.router)
    app.include_router(stock.router)
    app.include_router(notes.router)
    app.include_router(merges.router)
    app.include_router(activity.router)
    app.include_router(benchmark.router)
    app.include_router(alerts.router)
    app.include_router(alert_mail.router)
    app.include_router(report_mail.router)
    app.include_router(sales_times.router)
    app.include_router(reconciliation.router)
    for error, status_code in SERVICE_ERRORS.items():
        app.add_exception_handler(error, _responds_with(status_code))
    app.add_exception_handler(FileAlreadyImported, _file_already_imported)
    app.add_exception_handler(TooManyLogins, _too_many_logins)
    app.add_exception_handler(DataError, _null_character)
    # Peticiones mal formadas: los mensajes de Pydantic, en el idioma de la persona (entrada 47).
    app.add_exception_handler(RequestValidationError, validation_error_response)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_FILE_BYTES + BODY_MARGIN_BYTES)
    app.add_middleware(NoStoreMiddleware)
    app.add_middleware(LanguageMiddleware)          # Fuera de los que escriben mensajes (D119).
    app.add_middleware(RequestLogMiddleware, reporter=reporter_from_settings(settings))        # El último añadido es el más externo.
    return app


def _file_already_imported(request: Request, exc: FileAlreadyImported) -> JSONResponse:
    # D4: no es un error del archivo; se puede importar de nuevo confirmándolo.
    return JSONResponse({"detail": i18n.render(str(exc)), "previous_batch_id": str(exc.previous_batch_id)},
                        status_code=status.HTTP_409_CONFLICT)


def _too_many_logins(request: Request, exc: TooManyLogins) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        headers={"Retry-After": str(exc.retry_after)})


def _null_character(request: Request, exc: DataError) -> JSONResponse:
    """PostgreSQL no admite el carácter nulo, y puede llegar en cualquier texto de la petición.

    psycopg lo rechaza antes de enviarlo; dentro de un JSON, lo rechaza PostgreSQL. Cualquier
    otro dato que no se pueda guardar es un fallo del programa, y sigue siendo un 500."""
    if not (isinstance(exc.orig, psycopg.errors.UntranslatableCharacter)
            or "NUL (0x00)" in str(exc.orig)):
        raise exc
    return JSONResponse({"detail": _("El texto contiene un carácter nulo, que no se admite: "
                                     "bórralo y vuelve a escribirlo.")},
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)


def _responds_with(status_code: int):
    def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": i18n.render(str(exc))}, status_code=status_code)
    return handler


app = create_app()
