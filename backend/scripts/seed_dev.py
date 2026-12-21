"""Crea el usuario de desarrollo y su empresa de demostración (D21 y D33).

Con ese usuario se entra en la aplicación en local: su email y su contraseña son
DEV_USER_EMAIL y DEV_USER_PASSWORD de .env. Se puede ejecutar varias veces: si ya
existen, no crea nada; a un usuario sin contraseña le pone la de .env.

Uso (desde backend/ con el entorno virtual activado y la base de datos migrada):

    python scripts/seed_dev.py
"""

import sys
from pathlib import Path

from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.engine import get_engine  # noqa: E402
from app.services.auth import MIN_PASSWORD_LENGTH  # noqa: E402
from app.services.dev_seed import seed_dev_data  # noqa: E402


def main() -> None:
    settings = get_settings()
    if settings.dev_user_password is None or not settings.dev_user_password.get_secret_value():
        sys.exit("Falta DEV_USER_PASSWORD en .env: es la contraseña con la que entrará el "
                 "usuario de desarrollo (ver .env.example).")
    if len(settings.dev_user_password.get_secret_value()) < MIN_PASSWORD_LENGTH:
        sys.exit(f"DEV_USER_PASSWORD, en .env, tiene que tener al menos {MIN_PASSWORD_LENGTH} "
                 "caracteres (D58).")
    with Session(get_engine()) as session:
        seed = seed_dev_data(session, email=settings.dev_user_email,
                             password=settings.dev_user_password.get_secret_value())
    print(f"Usuario de desarrollo: {settings.dev_user_email}, con la contraseña de DEV_USER_PASSWORD")
    print(f"Empresa de demostración: {seed.company_id}")
    print("Entra en http://localhost:5173 con ese email y esa contraseña.")


if __name__ == "__main__":
    main()
