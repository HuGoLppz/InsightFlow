"""Prepara la demostración con «Lindera Moda», una marca de ropa inventada.

1. Escribe los archivos en backend/sample-data/demo/ (fuera de Git): el histórico, lo «de esta
   semana» para importarlo delante del público, uno con errores y los perfiles en JSON.
2. Con --cargar, crea en la base de datos de trabajo la empresa «Lindera Moda (demo)» del usuario
   de desarrollo, con su equipo, sus tres perfiles, el histórico, existencias, objetivos, notas
   y vistas. No toca ninguna otra empresa. La contraseña del equipo es DEV_USER_PASSWORD, de
   .env; si no está, la pide.

Las ventas llegan hasta ayer; con --hasta, hasta otro día. Qué enseñar y en qué orden está en
docs/DEMO.md.

Uso (desde backend/, con el entorno activado; para cargar, con los contenedores levantados):

    python scripts/seed_demo.py [--cargar] [--hasta 2026-12-27]
"""

import argparse
import getpass
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.engine import get_engine  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth, demo_data, demo_seed  # noqa: E402
from app.services.storage import storage_from_settings  # noqa: E402

FOLDER = BACKEND_DIR / "sample-data" / "demo"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cargar", action="store_true", help="crea la empresa en la base de datos")
    parser.add_argument("--hasta", type=date.fromisoformat, help="último día con ventas (por defecto, ayer)")
    parser.add_argument("--carpeta", type=Path, default=FOLDER, help="dónde escribir los archivos")
    args = parser.parse_args()
    yesterday = datetime.now(ZoneInfo(demo_data.TIMEZONE)).date() - timedelta(days=1)
    end = args.hasta or yesterday
    if end > yesterday:
        sys.exit("--hasta no puede pasar de ayer.")

    demo = demo_data.build(end)
    files = demo_data.write(demo, args.carpeta)
    print(f"Archivos en {args.carpeta}, con ventas del {demo.start:%d/%m/%Y} al {end:%d/%m/%Y}")
    if not args.cargar:
        return

    settings = get_settings()
    password = settings.dev_user_password.get_secret_value() if settings.dev_user_password else ""
    if not password:
        password = getpass.getpass("Contraseña para las cuentas del equipo (no se ve al escribir): ")
    if len(password) < auth.MIN_PASSWORD_LENGTH:
        sys.exit(f"La contraseña tiene que tener al menos {auth.MIN_PASSWORD_LENGTH} caracteres (D58).")
    with Session(get_engine()) as session:
        email = auth.normalize_email(settings.dev_user_email)
        user_id = session.scalar(select(User.id).where(User.email == email))
        if user_id is None:
            user_id = auth.create_user(session, email=email, display_name="Usuario de desarrollo",
                                       password=password).id
        try:
            seeded = demo_seed.seed(session, user_id=user_id, password=password, demo=demo, files=files,
                                    storage=storage_from_settings(settings), say=print)
        except demo_seed.AlreadyThere:
            sys.exit(f"Ya existe «{demo_seed.COMPANY_NAME}». Para rehacerla, bórrala antes en sus ajustes.")
    for name, imported, errors in seeded.imported:
        print(f"  {name}: {imported} filas importadas, {errors} con errores")
    print(f"Empresa creada: {demo_seed.COMPANY_NAME}. La ves con {settings.dev_user_email}, con su contraseña "
          "de siempre, y con las cuentas del equipo, con la que acabas de dar o la de DEV_USER_PASSWORD:")
    for email, name, role in demo_seed.TEAM:
        print(f"  {email} ({name}, {role})")


if __name__ == "__main__":
    main()
