"""Descargar todos los datos de una empresa (D96)."""

import threading
from collections.abc import Callable, Hashable

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.i18n import _
from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep, StorageDep
from app.core.config import get_settings
from app.models import Company
from app.services import auth, data_export
from app.services.access import AccessDenied, Permission
from app.services.export import file_name

router = APIRouter(prefix="/companies/{company_id}", tags=["exportar"])

# Cada descarga lee todos los datos y ocupa una conexión mientras dura: una por empresa y, en
# cada proceso de la API, dos en total.
MAX_AT_ONCE = 2


class Slots:
    def __init__(self, limit: int) -> None:
        self._limit, self._busy, self._lock = limit, set(), threading.Lock()

    def take(self, key: Hashable) -> bool:
        with self._lock:
            if key in self._busy or len(self._busy) >= self._limit:
                return False
            self._busy.add(key)
            return True

    def release(self, key: Hashable) -> None:
        with self._lock:
            self._busy.discard(key)


slots = Slots(MAX_AT_ONCE)


class _Download(StreamingResponse):
    """Libera el hueco cuando acaba de enviarse, o cuando quien descarga se va."""

    def __init__(self, content, release: Callable[[], None], **kwargs) -> None:
        super().__init__(content, **kwargs)
        self._release = release

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._release()


@router.get("/data-download", response_class=StreamingResponse, responses={200: {
    "description": "Un ZIP con las ventas, los perfiles y los archivos originales",
    "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}}}})
def download_data(access: CompanyAccessDep, user: CurrentUser, session: SessionDep,
                  storage: StorageDep):
    """Todos los datos de la empresa en un ZIP, que se hace mientras se descarga. Solo el
    propietario."""
    access.require(Permission.DOWNLOAD_ALL)
    # Es un GET, y la cuenta compartida de una demo (D66) solo consulta: se frena aquí.
    if auth.is_shared_account(get_settings(), user.email):
        raise AccessDenied(_("la cuenta compartida de la demostración no puede descargar los datos"))
    name = file_name([session.get(Company, access.company_id).name, _("datos")], "zip")
    if not slots.take(access.company_id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            _("Ya se está preparando una descarga. Espera a que termine e inténtalo "
                            "otra vez."))
    return _Download(data_export.generate(session, access=access, storage=storage),
                     lambda: slots.release(access.company_id), media_type="application/zip",
                     headers={"Content-Disposition": f'attachment; filename="{name}"',
                              "Cache-Control": "no-store"})
