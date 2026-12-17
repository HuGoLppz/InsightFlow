"""Guarda el esquema OpenAPI de la API en el frontend (tarea 4.1).

El frontend genera con él sus tipos de TypeScript (`npm run api:types`). No hace
falta arrancar la API ni la base de datos: el esquema sale de la aplicación.

Uso (desde backend/ con el entorno virtual activado), cada vez que cambie un
endpoint o un esquema de la API:

    python scripts/export_openapi.py

tests/api/test_openapi_contract.py falla si la copia está desfasada.
"""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app  # noqa: E402

TARGET = BACKEND_DIR.parent / "frontend" / "src" / "api" / "openapi.json"


def main() -> None:
    schema = create_app().openapi()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Esquema guardado en {TARGET}")


if __name__ == "__main__":
    main()
