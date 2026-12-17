"""El contrato de la API que usa el frontend está al día (tarea 4.1).

El frontend genera sus tipos de TypeScript a partir de una copia del esquema
OpenAPI guardada en el repositorio. Si un endpoint cambia y nadie la regenera,
el frontend compilaría contra una API que ya no existe: este test lo detecta.
"""

import json
from pathlib import Path

from app.main import create_app

OPENAPI_COPY = Path(__file__).resolve().parents[3] / "frontend" / "src" / "api" / "openapi.json"


def test_the_frontend_copy_of_the_openapi_schema_matches_the_api():
    assert OPENAPI_COPY.exists(), f"Falta {OPENAPI_COPY}: genérala con «python scripts/export_openapi.py»"
    copy = json.loads(OPENAPI_COPY.read_text(encoding="utf-8"))

    assert copy == create_app().openapi(), (
        "El esquema OpenAPI del frontend está desfasado. Desde backend/: "
        "«python scripts/export_openapi.py»; después, desde frontend/: «npm run api:types»")
