"""Copias de seguridad de la base de datos y de los archivos originales (D65).

Cada copia es una carpeta con la fecha en el nombre, dentro de BACKUP_DIR:

    20261222T031500Z/database.dump    volcado de pg_dump (formato propio, comprimido)
    20261222T031500Z/manifest.json    qué archivos originales había y su SHA-256
    originales/{empresa}/{carga}/…    los archivos, una sola vez para todas las copias

Un archivo original no cambia nunca, así que no hace falta repetirlo en cada copia:
se guarda uno y se borra cuando ninguna copia lo nombra. Si el guardado se ha dañado, la
copia siguiente lo repone desde el almacenamiento. Se conservan 7 copias
diarias y 4 semanales: un dato borrado en la aplicación desaparece de las copias
cuando caducan, en un mes más o menos.

Las copias contienen datos de clientes: BACKUP_DIR está fuera de Git y no debería
estar en el mismo disco que la base de datos.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath

from sqlalchemy import URL, text
from sqlalchemy.engine import make_url

from app.core.config import ROOT_DIR, Settings
from app.db.engine import create_db_engine
from app.services.storage import LocalStorage, Storage

logger = logging.getLogger(__name__)

DAILY_COPIES = 7
WEEKLY_COPIES = 4

_NAME_FORMAT = "%Y%m%dT%H%M%SZ"
_NAME = re.compile(r"\d{8}T\d{6}Z")
_UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
# {empresa}/{carga}/original.csv: lo demás que haya en la carpeta no es de una carga.
_ORIGINAL = re.compile(rf"{_UUID}/{_UUID}/[^/]+")
_PARTIAL = ".incompleta-"
_ROLE = "insightflow_app"       # El de las políticas por empresa; pg_dump no copia los roles.


# En Windows, la copia programada no abre una ventana de consola. En los demás no existe.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class BackupError(Exception):
    """Un problema que se explica tal cual a quien ejecuta el script."""


@dataclass(frozen=True, slots=True)
class Backup:
    path: Path
    created_at: datetime
    files: dict[str, str]           # Clave en el almacenamiento -> SHA-256.
    skipped: tuple[str, ...] = ()   # Borrados por la aplicación mientras se copiaba.

    @property
    def name(self) -> str:
        return self.path.name


# --- Programas de PostgreSQL -----------------------------------------------------

def _command(settings: Settings, program: str, url: URL, *args: str) -> tuple[list[str], dict[str, str]]:
    """El comando y su entorno. La contraseña nunca va en los argumentos: se verían."""
    if settings.pg_tools == "docker":
        # Dentro del contenedor, por el socket local: no hace falta contraseña.
        return (["docker", "compose", "--project-directory", str(ROOT_DIR), "exec", "-T", "db", program,
                 "--username", url.username or "", *args], dict(os.environ))
    env = dict(os.environ) | {"PGPASSWORD": url.password or ""}
    return ([program, "--host", url.host or "", "--port", str(url.port or 5432), "--no-password",
             "--username", url.username or "", *args], env)


def _run(command: list[str], env: dict[str, str], **streams) -> None:
    try:
        done = subprocess.run(command, env=env, stderr=subprocess.PIPE, creationflags=_NO_WINDOW, **streams)
    except FileNotFoundError:
        raise BackupError(f"no se encuentra el programa «{command[0]}»; revisa PG_TOOLS en .env") from None
    if done.returncode != 0:
        detail = done.stderr.decode("utf-8", "replace").strip()
        raise BackupError(f"ha fallado una herramienta de PostgreSQL: {detail or done.returncode}")


DOCKER_WAIT_S = 240


def ensure_database(settings: Settings, *, wait_s: float = DOCKER_WAIT_S, run=subprocess.run, sleep=time.sleep) -> None:
    """Si la base de datos está en Docker y no responde, lo abre y espera. La copia programada se
    hace a una hora en la que puede estar cerrado (D149)."""
    if settings.pg_tools != "docker":
        return

    def works(*command: str) -> bool:
        try:
            return run(["docker", *command], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=_NO_WINDOW, timeout=120).returncode == 0
        except FileNotFoundError:
            raise BackupError("no se encuentra el programa «docker»; revisa PG_TOOLS en .env") from None
        except subprocess.TimeoutExpired:
            return False

    if not works("info"):
        logger.info("Docker está cerrado: se abre para hacer la copia")
        works("desktop", "start", "--detach")
        for _ in range(int(wait_s // 5)):
            if works("info"):
                break
            sleep(5)
        else:
            raise BackupError("Docker Desktop está cerrado y no se ha podido abrir")
    # Si ya está en marcha, no cambia nada.
    if not works("compose", "--project-directory", str(ROOT_DIR), "up", "-d", "--wait", "--no-recreate", "db"):
        raise BackupError("Docker está abierto, pero la base de datos no arranca")


# --- Crear -----------------------------------------------------------------------

def create(settings: Settings, storage: Storage, *, now: datetime | None = None,
           database: URL | None = None) -> Backup:
    """Hace una copia nueva. Si algo falla, no queda una copia a medias con nombre de buena."""
    created_at = (now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    root = settings.backup_dir
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = root / created_at.strftime(_NAME_FORMAT)
    if target.exists():
        raise BackupError(f"ya existe la copia {target.name}")
    partial = root / f"{_PARTIAL}{target.name}"
    partial.mkdir(mode=0o700)
    try:
        url = database or settings.database_url
        # Primero la base de datos: así están los archivos de todas las cargas que nombra.
        with (partial / "database.dump").open("wb") as dump:
            command, env = _command(settings, "pg_dump", url, "--format=custom", "--no-owner",
                                    # Se vuelven a calcular (D68).
                                    "--exclude-table-data=analysis_results",
                                    "--dbname", url.database or "")
            _run(command, env, stdin=subprocess.DEVNULL, stdout=dump)

        known = _known_hashes(root)
        files: dict[str, str] = {}
        skipped: list[str] = []
        for key in filter(_ORIGINAL.fullmatch, storage.keys("")):
            try:
                files[key] = _keep_original(storage, key, _original(root, key), known.get(key))
            except FileNotFoundError:
                skipped.append(key)
        (partial / "manifest.json").write_text(json.dumps(
            {"created_at": created_at.isoformat(), "database": url.database, "files": files},
            ensure_ascii=False, indent=2), encoding="utf-8")
        partial.rename(target)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    logger.info("copia de seguridad creada", extra={"backup": target.name, "files": len(files)})
    return Backup(target, created_at, files, tuple(skipped))


def _original(root: Path, key: str) -> Path:
    return root.joinpath("originales", *PurePosixPath(key).parts)


def _known_hashes(root: Path) -> dict[str, str]:
    """La huella de cada archivo según la copia más antigua que lo nombra: un original no
    cambia nunca, así que otra distinta es de un archivo dañado."""
    known: dict[str, str] = {}
    for name in names(root):
        try:
            files = _read(root / name).files
        except BackupError as exc:
            logger.warning("%s; se sigue con las demás", exc)
            continue
        known = files | known
    return known


def _keep_original(storage: Storage, key: str, kept: Path, known: str | None) -> str:
    """Guarda el archivo si falta o si el guardado está dañado, y devuelve su huella.

    Con una huella conocida se devuelve siempre esa: si el del almacenamiento también
    estuviera dañado, `verify` lo dirá en vez de darlo por bueno."""
    if known is not None and kept.is_file():
        if _sha256(kept) == known:
            return known
        logger.warning("el archivo %s de las copias está dañado; se repone", key)
    kept.parent.mkdir(parents=True, exist_ok=True)
    partial = kept.with_name(f"{_PARTIAL}{kept.name}")
    with storage.local_copy(key) as source:
        shutil.copyfile(source, partial)
    partial.replace(kept)
    return known or _sha256(kept)


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


# --- Consultar y caducar ----------------------------------------------------------

def names(root: Path) -> list[str]:
    """Los nombres de las copias, de la más antigua a la más reciente, se puedan leer o no."""
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and _NAME.fullmatch(p.name))


def list_backups(root: Path) -> list[Backup]:
    """Todas las copias. Si una no se puede leer, falla: sin saber qué archivos nombra, no
    se puede decidir cuáles sobran (`prune`)."""
    return [_read(root / name) for name in names(root)]


def _read(path: Path) -> Backup:
    try:
        files = json.loads((path / "manifest.json").read_text(encoding="utf-8"))["files"]
        if not isinstance(files, dict):
            raise ValueError("no trae la lista de archivos")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BackupError(f"la copia {path.name} no se puede leer ({exc})") from None
    return Backup(path, datetime.strptime(path.name, _NAME_FORMAT).replace(tzinfo=UTC), files)


def to_keep(moments: list[datetime], now: datetime) -> set[datetime]:
    """Qué copias se conservan: la última de cada día y de cada semana (de lunes a domingo).

    Cuenta el tiempo y no el número de copias: si un día no se hizo, no se guarda otra
    más antigua en su lugar, y lo borrado caduca igual. La más reciente se conserva
    siempre."""
    today = now.astimezone(UTC).date()
    monday = today - timedelta(days=today.weekday())
    last_of: dict[tuple[str, object], datetime] = {}
    for moment in sorted(moments):
        day = moment.astimezone(UTC).date()
        week = day - timedelta(days=day.weekday())
        if day > today - timedelta(days=DAILY_COPIES):
            last_of["day", day] = moment
        if week > monday - timedelta(weeks=WEEKLY_COPIES):
            last_of["week", week] = moment
    return set(last_of.values()) | ({max(moments)} if moments else set())


def prune(root: Path, *, now: datetime | None = None) -> list[str]:
    """Borra las copias caducadas y los originales que ya no nombra ninguna."""
    backups = list_backups(root)
    keep = to_keep([b.created_at for b in backups], now or datetime.now(UTC))
    expired = [b for b in backups if b.created_at not in keep]
    for backup in expired:
        shutil.rmtree(backup.path)

    named = {key for b in backups if b.created_at in keep for key in b.files}
    originals = LocalStorage(root / "originales")
    for key in originals.keys(""):
        if key not in named:
            path = originals.root / key
            path.unlink()
            for folder in (path.parent, path.parent.parent):    # Carga y empresa, si quedan vacías.
                if folder != originals.root and not any(folder.iterdir()):
                    folder.rmdir()
    return [b.name for b in expired]


# --- Restaurar -------------------------------------------------------------------

def find(root: Path, name: str) -> Backup:
    """Una copia. Solo se lee esa: otra dañada no impide restaurarla."""
    if name not in names(root):
        raise BackupError(f"no existe la copia «{name}» en {root}")
    return _read(root / name)


def verify(root: Path, backup: Backup) -> None:
    """Comprueba que están todos los archivos y que no han cambiado."""
    if not (backup.path / "database.dump").is_file():
        raise BackupError(f"a la copia {backup.name} le falta database.dump")
    for key, sha256 in backup.files.items():
        path = _original(root, key)
        if not path.is_file() or _sha256(path) != sha256:
            raise BackupError(f"a la copia {backup.name} le falta el archivo {key}, o está dañado")


def restore(settings: Settings, backup: Backup, *, database: str, storage: Storage) -> int:
    """Restaura en una base de datos vacía, que se crea si no existe. Nunca sobre otra.

    Devuelve cuántos archivos originales ha copiado; los que ya están, no se tocan."""
    root = settings.backup_dir
    verify(root, backup)
    url = make_url(settings.database_url).set(database=database)
    _prepare_database(settings, url)

    with (backup.path / "database.dump").open("rb") as dump:
        command, env = _command(settings, "pg_restore", url, "--no-owner", "--exit-on-error",
                                "--single-transaction", "--dbname", database)
        _run(command, env, stdin=dump, stdout=subprocess.DEVNULL)

    existing = set(storage.keys(""))
    missing = [key for key in backup.files if key not in existing]
    for key in missing:
        storage.save(key, _original(root, key))
    return len(missing)


def _prepare_database(settings: Settings, url: URL) -> None:
    admin = create_db_engine(url.set(database="postgres"), settings)
    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            quote = conn.dialect.identifier_preparer.quote_identifier
            name = quote(url.database or "")
            if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"),
                               {"name": url.database}):
                conn.execute(text(f"CREATE DATABASE {name}"))
            if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": _ROLE}):
                conn.execute(text(f"CREATE ROLE {_ROLE} NOLOGIN"))
            conn.execute(text(f"GRANT {_ROLE} TO CURRENT_USER"))
    finally:
        admin.dispose()

    target = create_db_engine(url, settings)
    try:
        with target.connect() as conn:
            tables = conn.scalar(text(
                "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"))
            if tables:
                raise BackupError(f"la base de datos «{url.database}» no está vacía: restaura en una nueva")
            # Los ajustes de la base de datos no van en el volcado (migración 615319379bb8).
            conn.execute(text(f"ALTER DATABASE {name} SET TimeZone TO 'UTC'"))
            conn.commit()
    finally:
        target.dispose()
