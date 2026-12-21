"""Copias de seguridad de la base de datos y de los archivos originales (D65).

Uso (desde backend/ con el entorno virtual activado):

    python scripts/backup.py crear          una copia nueva, y borra las caducadas
    python scripts/backup.py listar
    python scripts/backup.py comprobar 20261222T031500Z
    python scripts/backup.py restaurar 20261222T031500Z --base insightflow_restaurada --archivos C:/ruta

Se conservan 7 copias diarias y 4 semanales, en BACKUP_DIR. Hay que programarlo una vez
al día (cron, o el Programador de tareas de Windows): no se ejecuta solo.

«restaurar» solo escribe en una base de datos vacía, que crea si no existe. Los archivos van a
la carpeta de --archivos o, con --al-almacenamiento, al de la aplicación (STORAGE_BACKEND).
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.services import backup  # noqa: E402
from app.services.storage import LocalStorage, storage_from_settings  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Copias de seguridad de InsightFlow.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("crear", help="hace una copia y borra las caducadas")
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
    try:
        if args.command == "crear":
            made = backup.create(settings, storage_from_settings(settings))
            print(f"Copia {made.name} creada en {root}, con {len(made.files)} archivos originales.")
            if made.skipped:
                print(f"{len(made.skipped)} archivos se borraron en la aplicación mientras se copiaba.")
            for name in backup.prune(root):
                print(f"Copia {name} borrada: ha caducado.")
        elif args.command == "listar":
            found = backup.list_backups(root)
            for item in found:
                size = (item.path / "database.dump").stat().st_size / 1_048_576
                print(f"{item.name}  {size:8.1f} MB  {len(item.files)} archivos originales")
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
