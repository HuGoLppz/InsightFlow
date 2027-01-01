"""Copias de seguridad de la base de datos y de los archivos originales (D65).

Uso (desde backend/ con el entorno virtual activado):

    python scripts/backup.py crear          una copia nueva, y borra las caducadas
    python scripts/backup.py listar
    python scripts/backup.py comprobar 20261222T031500Z
    python scripts/backup.py restaurar 20261222T031500Z --base insightflow_restaurada --archivos C:/ruta

Se conservan 7 copias diarias y 4 semanales, en BACKUP_DIR. No se ejecuta solo: en Windows lo
programa scripts/schedule_backup.ps1; en Linux, cron. Con «crear --registro», el resultado se
añade también a BACKUP_DIR/registro.log.

«restaurar» solo escribe en una base de datos vacía, que crea si no existe. Los archivos van a
la carpeta de --archivos o, con --al-almacenamiento, al de la aplicación (STORAGE_BACKEND).
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.services import backup  # noqa: E402
from app.services.storage import LocalStorage, storage_from_settings  # noqa: E402


def create_copy(settings: Settings) -> list[str]:
    """Hace la copia, borra las caducadas y dice qué ha hecho."""
    root = settings.backup_dir
    made = backup.create(settings, storage_from_settings(settings))
    done = [f"Copia {made.name} creada en {root}, con {len(made.files)} archivos originales."]
    if made.skipped:
        done.append(f"{len(made.skipped)} archivos se borraron en la aplicación mientras se copiaba.")
    return done + [f"Copia {name} borrada: ha caducado." for name in backup.prune(root)]


def create_and_record(settings: Settings) -> None:
    """Como «crear», y lo apunta: en una tarea programada nadie ve la pantalla."""
    try:
        backup.ensure_database(settings)        # A esa hora, Docker puede estar cerrado.
        message, failed = " ".join(create_copy(settings)), False
    except Exception as exc:        # También lo imprevisto: si no se apunta, nadie se entera.
        known = isinstance(exc, backup.BackupError)
        message, failed = f"ERROR: {exc if known else f'{type(exc).__name__}: {exc}'}", True
    settings.backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (settings.backup_dir / "registro.log").open("a", encoding="utf-8") as log:
        log.write(f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}  {' '.join(message.split())}\n")
    print(message)
    if failed:
        sys.exit(1)


def describe(root: Path, name: str) -> str:
    """Una línea de «listar». Una copia dañada se dice, y se siguen viendo las demás."""
    try:
        item = backup.find(root, name)
        size = (item.path / "database.dump").stat().st_size / 1_048_576
    except backup.BackupError as exc:
        return f"AVISO: {exc}"
    except FileNotFoundError:
        return f"AVISO: a la copia {name} le falta database.dump"
    return f"{name}  {size:8.1f} MB  {len(item.files)} archivos originales"


def main() -> None:
    parser = argparse.ArgumentParser(description="Copias de seguridad de InsightFlow.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("crear", help="hace una copia y borra las caducadas")
    create.add_argument("--registro", action="store_true",
                        help="añade el resultado a registro.log, para la copia programada")
    commands.add_parser("listar", help="enseña las copias que hay")
    check = commands.add_parser("comprobar", help="comprueba que una copia está completa")
    check.add_argument("copia")
    restore = commands.add_parser("restaurar", help="restaura una copia en una base de datos vacía")
    restore.add_argument("copia")
    restore.add_argument("--base", required=True, help="base de datos vacía; se crea si no existe")
    files = restore.add_mutually_exclusive_group(required=True)
    files.add_argument("--archivos", type=Path, help="carpeta para los archivos originales")
    files.add_argument("--al-almacenamiento", action="store_true",
                       help="al almacenamiento de la aplicación; no cambia los que ya están")
    args = parser.parse_args()

    settings = get_settings()
    root = settings.backup_dir
    if args.command == "crear" and args.registro:
        create_and_record(settings)
        return
    try:
        if args.command == "crear":
            for line in create_copy(settings):
                print(line)
        elif args.command == "listar":
            found = backup.names(root)
            for name in found:
                print(describe(root, name))
            if not found:
                print(f"No hay copias en {root}.")
        elif args.command == "comprobar":
            backup.verify(root, backup.find(root, args.copia))
            print(f"La copia {args.copia} está completa.")
        else:
            storage = storage_from_settings(settings) if args.al_almacenamiento else LocalStorage(args.archivos)
            copied = backup.restore(settings, backup.find(root, args.copia),
                                    database=args.base, storage=storage)
            print(f"Copia {args.copia} restaurada en la base de datos «{args.base}», "
                  f"con {copied} archivos originales copiados.")
    except backup.BackupError as exc:
        sys.exit(f"Error: {exc}.")


if __name__ == "__main__":
    main()
