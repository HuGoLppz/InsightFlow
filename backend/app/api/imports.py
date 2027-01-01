"""Endpoints de importación: subir, seguir, revisar y confirmar cargas (T9, D20, D23).

Subir un archivo solo lo guarda y deja la carga en cola: la respuesta es
inmediata (202). El trabajador (python -m app.worker) la procesa, y el usuario
consulta su estado, revisa el resumen y las incidencias, y la confirma o la
descarta.

Antes de subirlo, el asistente puede inspeccionarlo (/inspect): leerlo sin
guardarlo, para ver sus columnas y elegir o crear el perfil (T36). Y probar con
él un perfil todavía sin guardar (/preview).
"""

import tempfile
import uuid
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.i18n import _, number
from app.api.api_keys import Uploader, get_uploader
from app.api.deps import CompanyAccessDep, SessionDep, StorageDep
from app.core.config import get_settings
from app.schemas.imports import (BatchOut, BatchPage, InspectionOut, IssuePage, OverlapsOut,
                                 OverviewOut, PreviewOut)
from app.services import profiles
from app.services.access import AccessDenied, Permission
from app.services.imports import inspection, overlaps, overview, persistence, preview, queue
from app.services.imports.issues import Level
from app.services.imports.persistence import MAX_FILE_BYTES
from app.services.imports.profile import ImportProfile

router = APIRouter(prefix="/companies/{company_id}/imports", tags=["importaciones"])

SUPPORTED_SUFFIXES = (".csv", ".xlsx")
_CHUNK = 1024 * 1024


@router.post("", response_model=BatchOut, status_code=status.HTTP_202_ACCEPTED)
def upload_file(
    file: UploadFile,
    uploader: Annotated[Uploader, Depends(get_uploader)],
    session: SessionDep,
    storage: StorageDep,
    profile_id: Annotated[uuid.UUID | None, Form()] = None,
    allow_duplicate_file: Annotated[bool, Form()] = False,
):
    """Sube un archivo y deja la carga en cola, con un perfil de la empresa.

    Si la empresa ya tiene ese archivo en una carga activa, responde 409 con la
    carga anterior (`previous_batch_id`); para importarlo igualmente, se vuelve a
    enviar con `allow_duplicate_file` (D4).

    También la usa un programa, con una clave en `Authorization: Bearer …` (D93): sube con el
    perfil de la clave (no hace falta `profile_id`) y no puede repetir un archivo.
    """
    access = uploader.access
    uploader.require_kind("sales")
    access.require(Permission.IMPORT)       # Antes de copiar nada.
    if uploader.key_profile_id is not None:
        if profile_id not in (None, uploader.key_profile_id):
            raise AccessDenied(_("esta clave solo sube archivos con su perfil"))
        if allow_duplicate_file:
            raise AccessDenied(_("con una clave no se puede importar otra vez un archivo: hazlo "
                               "desde la aplicación"))
        profile_id = uploader.key_profile_id
    elif profile_id is None:
        raise RequestValidationError([{"type": "missing", "loc": ("body", "profile_id"),
                                       "msg": "Field required", "input": None}])  # i18n: no (Pydantic)
    filename, suffix = _supported_name(file)
    row = profiles.get_usable_profile(session, access=access, profile_id=profile_id)
    profile = profiles.parse_definition(row)
    if profile is None:
        raise profiles.ProfileInvalid()

    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"subida{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return queue.enqueue_import(
            session, access=access, path=path, profile=profile, profile_id=row.id,
            storage=storage, original_filename=filename, max_bytes=MAX_FILE_BYTES,
            allow_duplicate_file=allow_duplicate_file, api_key_name=uploader.key_name,
            max_unfinished=get_settings().import_max_unfinished_per_company)


@router.post("/inspect", response_model=InspectionOut)
def inspect_file(
    file: UploadFile,
    access: CompanyAccessDep,
    session: SessionDep,
    sheet_name: Annotated[str | None, Form(min_length=1)] = None,
    encoding: Annotated[str | None, Form(min_length=1)] = None,
    csv_delimiter: Annotated[str | None, Form(min_length=1, max_length=1)] = None,
    skip_rows: Annotated[int | None, Form(ge=0, le=1000)] = None,
):
    """Lee un archivo sin guardarlo ni importarlo, para el asistente (T36).

    Devuelve cómo se ha leído (lo que no se indica, se detecta), sus columnas, las
    primeras filas, los valores de las columnas con pocos valores distintos, qué
    perfiles de la empresa encajan con él y qué columna parece cada campo (D39).
    El archivo se borra al responder: para importarlo, se sube después."""
    access.require(Permission.IMPORT)
    _, suffix = _supported_name(file)
    candidates = [inspection.ProfileCandidate(id=row.id, name=row.name,
                                              profile=profiles.parse_definition(row))
                  for row in profiles.list_profiles(session, access=access)]
    choices = inspection.ReadingChoices(sheet_name=sheet_name, encoding=encoding,
                                        csv_delimiter=csv_delimiter, skip_rows=skip_rows)
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"inspeccion{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return inspection.inspect_file(path, choices, candidates)


@router.post("/preview", response_model=PreviewOut)
def preview_file(
    file: UploadFile,
    profile: Annotated[str, Form()],
    access: CompanyAccessDep,
):
    """Prueba un perfil todavía sin guardar con las primeras filas del archivo.

    `profile` es la definición del perfil en JSON, la misma que recibe
    POST …/profiles, y se valida con las mismas reglas. Devuelve las líneas que
    saldrían, sus incidencias y un recuento. No guarda nada."""
    access.require(Permission.IMPORT)
    _, suffix = _supported_name(file)
    definition = _profile_from_form(profile)
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"vista-previa{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return preview.preview_import(path, definition)


@router.post("/overview", response_model=OverviewOut)
def overview_file(
    file: UploadFile,
    profile_id: Annotated[uuid.UUID, Form()],
    access: CompanyAccessDep,
    session: SessionDep,
):
    """Cuántas ventas trae un archivo, de qué días y por cuánto, leído con un perfil (D133).

    No guarda nada. En un archivo largo solo mira las primeras filas, y `complete` lo dice."""
    access.require(Permission.IMPORT)
    _, suffix = _supported_name(file)
    row = profiles.get_usable_profile(session, access=access, profile_id=profile_id)
    definition = profiles.parse_definition(row)
    if definition is None:
        raise profiles.ProfileInvalid()
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"resumen{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return overview.overview_of(path, definition)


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


@router.get("/{batch_id}/overlaps", response_model=OverlapsOut)
def get_overlaps(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Líneas de la carga que ya están en otras confirmadas (D69), para avisar antes de confirmarla."""
    return overlaps.find(session, access=access, batch_id=batch_id)


@router.post("/{batch_id}/confirm", response_model=BatchOut)
def confirm_batch(batch_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep,
                  only_new: bool = False):
    """Da por buena una carga pendiente de revisar: desde ahora cuenta en los análisis.

    Con `only_new`, antes quita las líneas que ya están en otra carga confirmada (D137)."""
    return queue.confirm_batch(session, access=access, batch_id=batch_id, only_new=only_new)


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


def _supported_name(file: UploadFile) -> tuple[str, str]:
    """Nombre y extensión del archivo subido, si es de un formato que se admite."""
    # Solo el nombre: nunca se usa una ruta enviada por el cliente.
    filename = PureWindowsPath(file.filename or "archivo").name
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            _("formato no admitido: «{format}». Se admiten .csv y .xlsx",
                              format=suffix or filename))
    return filename, suffix


def _profile_from_form(text: str) -> ImportProfile:
    """El perfil enviado como texto JSON en un formulario.

    FastAPI no valida un modelo dentro de un campo de formulario, así que se valida
    aquí. Los errores salen como los de POST …/profiles, y en español (validation.py)."""
    try:
        return ImportProfile.model_validate_json(text)
    except ValidationError as exc:
        raise RequestValidationError(
            [error | {"loc": ("body", *error["loc"])} for error in exc.errors(include_url=False)]
        ) from None


def _copy_limited(file: UploadFile, target: Path, max_bytes: int) -> None:
    """Copia la subida a `target`, deteniéndose en cuanto supera el tamaño máximo (D16)."""
    written = 0
    with target.open("wb") as out:
        while chunk := file.file.read(_CHUNK):
            written += len(chunk)
            if written > max_bytes:
                raise HTTPException(
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    _("el archivo supera el tamaño máximo de {size} MB",
                      size=number(Decimal(max_bytes) / (1024 * 1024), 1)))
            out.write(chunk)
