"""Dónde se guardan los archivos originales de las cargas (D15; etapa E, tarea E10).

Dos implementaciones con la misma interfaz:

- LocalStorage: una carpeta del disco. Por defecto, y la de desarrollo. Solo
  sirve si la API y el trabajador están en la misma máquina.
- S3Storage: un bucket compatible con S3 (AWS S3, o SeaweedFS en local). La API
  y los trabajadores pueden estar en máquinas distintas.

Las claves son rutas relativas con «/»: {empresa}/{carga}/original.csv. Una
carga es un prefijo, «{empresa}/{carga}/».

STORAGE_BACKEND en .env elige cuál; storage_from_settings la construye.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


class StorageUnavailable(Exception):
    """El almacén no responde o rechaza la petición: el archivo puede estar bien (T50)."""

    def __init__(self, reason: object) -> None:
        super().__init__(f"el almacén de archivos no responde: {reason}")  # i18n: no (interno: a los registros)


class Storage(Protocol):
    def save(self, key: str, source: Path) -> None:
        """Guarda una copia de `source` con la clave `key`."""

    def keys(self, prefix: str) -> list[str]:
        """Las claves que empiezan por `prefix`, ordenadas. StorageUnavailable si no responde."""

    def local_copy(self, key: str):
        """Context manager: una ruta local con el contenido de `key`, para leerla.

        FileNotFoundError si no existe; StorageUnavailable si el almacén no responde."""

    def delete_prefix(self, prefix: str) -> None:
        """Borra todo lo que hay bajo `prefix`. Si no hay nada, no es un error; si algo no
        se puede borrar, sí."""

    def where(self, prefix: str) -> str:
        """Dónde está `prefix`, para los mensajes."""


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root.joinpath(*PurePosixPath(key).parts)

    def save(self, key: str, source: Path) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError(f"ya existe {target}")  # i18n: no (interno: a los registros)
        shutil.copyfile(source, target)

    def keys(self, prefix: str) -> list[str]:
        folder = self._path(prefix)
        if not folder.is_dir():
            return []
        return sorted(p.relative_to(self.root).as_posix() for p in folder.rglob("*") if p.is_file())

    @contextmanager
    def local_copy(self, key: str) -> Iterator[Path]:
        path = self._path(key)
        if not path.is_file():
            raise FileNotFoundError(f"no existe {path}")  # i18n: no (interno: a los registros)
        yield path              # Ya está en el disco: no hace falta copiarlo.

    def delete_prefix(self, prefix: str) -> None:
        try:
            shutil.rmtree(self._path(prefix))
        except FileNotFoundError:
            pass

    def where(self, prefix: str) -> str:
        return str(self._path(prefix))


class S3Storage:
    def __init__(self, client, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def save(self, key: str, source: Path) -> None:
        self.client.upload_file(str(source), self.bucket, key)

    def keys(self, prefix: str) -> list[str]:
        found: list[str] = []
        with _s3_errors():
            paginator = self.client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
                found += [item["Key"] for item in page.get("Contents", [])]  # i18n: no (interno: a los registros)
        return sorted(found)

    @contextmanager
    def local_copy(self, key: str) -> Iterator[Path]:
        # El importador lee con pandas y openpyxl, que necesitan un archivo: se
        # descarga a una carpeta temporal y se borra al terminar.
        with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
            path = Path(tmp) / PurePosixPath(key).name
            with _s3_errors(missing=self.where(key)):
                self.client.download_file(self.bucket, key, str(path))
            yield path

    def delete_prefix(self, prefix: str) -> None:
        keys = self.keys(prefix)
        for start in range(0, len(keys), 1000):     # Como mucho 1.000 por petición.
            done = self.client.delete_objects(Bucket=self.bucket, Delete={
                "Objects": [{"Key": key} for key in keys[start:start + 1000]], "Quiet": True})  # i18n: no (interno: a los registros)
            # Responde 200 aunque no haya podido con alguna: lo dice dentro.
            if failed := done.get("Errors"):  # i18n: no (interno: a los registros)
                first = failed[0]
                raise OSError(f"S3 no ha borrado {len(failed)} archivo(s); el primero, "  # i18n: no (interno: a los registros)
                              f"{self.where(first.get('Key', ''))}: {first.get('Code')}")

    def where(self, prefix: str) -> str:
        return f"s3://{self.bucket}/{prefix}"


@contextmanager
def _s3_errors(missing: str = "") -> Iterator[None]:
    """Los errores de boto3, como los de esta interfaz. Con `missing`, que falte es otro error."""
    from boto3.exceptions import Boto3Error
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        yield
    except (BotoCoreError, Boto3Error, ClientError) as exc:
        code = exc.response.get("Error", {}).get("Code") if isinstance(exc, ClientError) else None  # i18n: no (interno: a los registros)
        if missing and code in ("404", "NoSuchKey"):
            raise FileNotFoundError(f"no existe {missing}") from None  # i18n: no (interno: a los registros)
        raise StorageUnavailable(exc) from exc


def as_storage(value: Storage | Path | str) -> Storage:
    """Una ruta es una carpeta del disco; un almacenamiento se devuelve tal cual."""
    return LocalStorage(Path(value)) if isinstance(value, (Path, str)) else value


def s3_client(settings: Settings):
    import boto3
    from botocore.config import Config

    secret = settings.s3_secret_key.get_secret_value() if settings.s3_secret_key else None
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=secret,
        region_name=settings.s3_region,
        # Direcciones del tipo endpoint/bucket/clave: las que entienden los
        # servidores compatibles con S3 sin DNS propio.
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
    )


def storage_from_settings(settings: Settings) -> Storage:
    if settings.storage_backend == "s3":
        return S3Storage(s3_client(settings), settings.s3_bucket)
    return LocalStorage(settings.storage_dir)
