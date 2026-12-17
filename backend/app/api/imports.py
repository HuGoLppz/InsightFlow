"""Endpoints de importación: subir, seguir, revisar y confirmar cargas (T9, D20, D23).

Subir un archivo solo lo guarda y deja la carga en cola: la respuesta es
inmediata (202). El trabajador (python -m app.worker) la procesa, y el usuario
consulta su estado, revisa el resumen y las incidencias, y la confirma o la
descarta.
"""

import shutil
import tempfile
import uuid
from pathlib import Path, PureWindowsPath
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, UploadFile, status

from app.api.deps import CompanyAccessDep, SessionDep, StorageDirDep
from app.core.config import get_settings
from app.schemas.imports import BatchOut, BatchPage, IssuePage
from app.services import profiles
from app.services.access import Permission
from app.services.imports import persistence, queue
from app.services.imports.issues import Level
from app.services.imports.persistence import MAX_FILE_BYTES
from app.services.imports.profile import ImportProfile

router = APIRouter(prefix="/companies/{company_id}/imports", tags=["importaciones"])

SUPPORTED_SUFFIXES = (".csv", ".xlsx")
_CHUNK = 1024 * 1024


@router.post("", response_model=BatchOut, status_code=status.HTTP_202_ACCEPTED)
def upload_file(
    file: UploadFile,
    profile_id: Annotated[uuid.UUID, Form()],
    access: CompanyAccessDep,
    session: SessionDep,
    storage_dir: StorageDirDep,
    allow_duplicate_file: Annotated[bool, Form()] = False,
):
    """Sube un archivo y deja la carga en cola, con un perfil de la empresa.

    Si la empresa ya tiene ese archivo en una carga activa, responde 409 con la
    carga anterior (`previous_batch_id`); para importarlo igualmente, se vuelve a
    enviar con `allow_duplicate_file` (D4).
    """
    access.require(Permission.IMPORT)       # Antes de copiar nada.
    # Solo el nombre: nunca se usa una ruta enviada por el cliente.
    filename = PureWindowsPath(file.filename or "archivo").name
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"formato no admitido: «{suffix or filename}». Se admiten .csv y .xlsx")
    row = profiles.get_profile(session, access=access, profile_id=profile_id)
    profile = ImportProfile.model_validate(row.definition)

    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"subida{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return queue.enqueue_import(
            session, access=access, path=path, profile=profile, profile_id=row.id,
            storage_dir=storage_dir, original_filename=filename, max_bytes=MAX_FILE_BYTES,
            allow_duplicate_file=allow_duplicate_file,
            max_unfinished=get_settings().import_max_unfinished_per_company)


@router.get("", response_model=BatchPage)
def list_batches(access: CompanyAccessDep, session: SessionDep,
                 limit: Annotated[int, Query(ge=1, le=200)] = 50,
                 cursor: str | None = None):
    """Historial de cargas de la empresa, la más reciente primero.

    Por páginas: para la siguiente, se envía como `cursor` el `next_cursor` recibido."""
    page = persistence.list_batches(session, access=access, limit=limit, after=cursor)
    return BatchPage(items=page.items, next_cursor=page.next_cursor)


@router.get("/{batch_id}", response_model=BatchOut)
def get_batch(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Estado y resumen de una carga. El navegador lo consulta hasta que se procesa."""
    return persistence.get_batch(session, access=access, batch_id=batch_id)


@router.get("/{batch_id}/issues", response_model=IssuePage)
def list_issues(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep,
                level: Level | None = None,
                limit: Annotated[int, Query(ge=1, le=1000)] = 100,
                cursor: str | None = None):
    """Errores, advertencias y notas de la carga: primero los de toda la carga, después por fila.

    Por páginas, como el historial: `cursor` es el `next_cursor` de la página anterior."""
    persistence.get_batch(session, access=access, batch_id=batch_id)     # 404 si no es de la empresa.
    page = persistence.page_batch_issues(session, access=access, batch_id=batch_id, level=level,
                                         limit=limit, after=cursor)
    return IssuePage(
        total=persistence.count_batch_issues(session, access=access, batch_id=batch_id, level=level),
        items=page.items, next_cursor=page.next_cursor)


@router.post("/{batch_id}/confirm", response_model=BatchOut)
def confirm_batch(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Da por buena una carga pendiente de revisar: desde ahora cuenta en los análisis."""
    return queue.confirm_batch(session, access=access, batch_id=batch_id)


@router.post("/{batch_id}/discard", response_model=BatchOut)
def discard_batch(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Descarta una carga en cola, pendiente de revisar o fallida.

    Inmediato; el trabajador borra después sus líneas y su archivo (`purged_at`)."""
    return queue.discard_batch(session, access=access, batch_id=batch_id)


@router.post("/{batch_id}/revert", response_model=BatchOut)
def revert_batch(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Deshace una carga confirmada: sus líneas dejan de contar al momento.

    El trabajador borra después sus líneas y su archivo (`purged_at`)."""
    return persistence.revert_batch(session, access=access, batch_id=batch_id)


def _copy_limited(file: UploadFile, target: Path, max_bytes: int) -> None:
    """Copia la subida a `target`, deteniéndose en cuanto supera el tamaño máximo (D16)."""
    written = 0
    with target.open("wb") as out:
        while chunk := file.file.read(_CHUNK):
            written += len(chunk)
            if written > max_bytes:
                raise HTTPException(
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    f"el archivo supera el tamaño máximo de {max_bytes / (1024 * 1024):.1f} MB"
                    .replace(".", ","))
            out.write(chunk)
