"""Crea el usuario de desarrollo y su empresa de demostración (D21).

La API actúa como ese usuario mientras no haya login. Se puede ejecutar varias
veces: si ya existen, no crea nada.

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
from app.services.dev_seed import seed_dev_data  # noqa: E402


def main() -> None:
    email = get_settings().dev_user_email
    with Session(get_engine()) as session:
        seed = seed_dev_data(session, email=email)
    print(f"Usuario de desarrollo: {email}")
    print(f"Empresa de demostración: {seed.company_id}")
    print(f"Prueba: http://127.0.0.1:8000/companies/{seed.company_id}")


if __name__ == "__main__":
    main()
