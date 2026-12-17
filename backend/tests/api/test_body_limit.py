"""Límite del tamaño de las peticiones y concurrencia de la API (etapa E, tarea E8).

Antes, FastAPI recibía la subida entera (a disco) antes de que el endpoint
comprobara su tamaño: alguien podía enviar varios gigas y ocupar el servidor
hasta que terminaba. Ahora un middleware la corta en cuanto se pasa del límite,
o antes de empezar si la cabecera Content-Length ya lo dice.
"""

import anyio
import pytest
from fastapi import FastAPI, UploadFile
from fastapi.testclient import TestClient

from app.api.limits import BodySizeLimitMiddleware
from app.core.config import get_settings
from app.main import create_app, lifespan
from app.services.imports.persistence import MAX_FILE_BYTES

LIMIT = 1000


@pytest.fixture
def small_app():
    """Una aplicación mínima con un endpoint de subida y un límite de 1.000 bytes."""
    app = FastAPI()
    received = []

    @app.post("/subir")
    def subir(file: UploadFile):
        received.append(len(file.file.read()))
        return {"bytes": received[-1]}

    app.add_middleware(BodySizeLimitMiddleware, max_bytes=LIMIT)
    return TestClient(app), received


def test_a_body_within_the_limit_passes(small_app):
    client, received = small_app
    response = client.post("/subir", files={"file": ("a.csv", b"x" * 500)})
    assert (response.status_code, received) == (200, [500])


def test_a_declared_length_over_the_limit_is_refused_before_reading(small_app):
    client, received = small_app
    response = client.post("/subir", files={"file": ("a.csv", b"x" * 5000)})

    assert response.status_code == 413
    assert "tamaño" in response.json()["detail"]
    assert received == []


def test_a_body_without_declared_length_is_cut_when_it_goes_over(small_app):
    # Directamente por ASGI: el cliente de pruebas lee la petición entera antes de
    # pasarla a la aplicación, y aquí importa cuánto se llega a leer.
    client, received = small_app
    body = (b"--limite\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.csv\"\r\n"
            b"Content-Type: text/csv\r\n\r\n" + b"y" * 10_000 + b"\r\n--limite--\r\n")
    chunks = [body[i:i + 100] for i in range(0, len(body), 100)]
    pulled, sent = [], []

    async def receive():
        if len(pulled) < len(chunks):
            pulled.append(1)
            return {"type": "http.request", "body": chunks[len(pulled) - 1],
                    "more_body": len(pulled) < len(chunks)}
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
             "method": "POST", "scheme": "http", "path": "/subir", "raw_path": b"/subir",
             "query_string": b"", "root_path": "", "server": ("test", 80), "client": ("c", 1),
             "headers": [(b"content-type", b"multipart/form-data; boundary=limite")]}
    anyio.run(client.app, scope, receive, send)

    assert sent[0]["status"] == 413
    assert received == []
    assert len(pulled) <= LIMIT // 100 + 1      # Se cortó al pasarse, sin leer el resto.
    assert len(pulled) < len(chunks)


def test_an_invalid_content_length_is_a_bad_request(small_app):
    client, _ = small_app
    response = client.post("/subir", content=b"x", headers={"content-length": "mucho"})
    assert response.status_code == 400


def test_the_app_limits_bodies_to_the_file_limit_plus_a_margin():
    app = create_app()
    (limit,) = [m.kwargs["max_bytes"] for m in app.user_middleware
                if m.cls is BodySizeLimitMiddleware]
    assert MAX_FILE_BYTES < limit <= MAX_FILE_BYTES + 1024 * 1024


def test_the_number_of_api_threads_is_configurable(monkeypatch):
    monkeypatch.setattr(get_settings(), "api_threads", 7)

    async def threads_inside_the_app():
        async with lifespan(create_app()):
            return anyio.to_thread.current_default_thread_limiter().total_tokens

    assert anyio.run(threads_inside_the_app) == 7
