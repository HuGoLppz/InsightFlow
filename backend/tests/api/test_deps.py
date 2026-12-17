"""Dependencias de la API tal como las usa la aplicación arrancada, sin sustituirlas.

Los tests de los endpoints sustituyen `get_storage` por una carpeta temporal
(tests/api/conftest.py), así que no prueban la versión real. Un fallo en ella
solo se vería al subir un archivo con la API arrancada.
"""

from pathlib import Path

from app.api import deps
from app.core.config import get_settings
from app.services.storage import LocalStorage


def test_storage_comes_from_the_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()
    deps.get_storage.cache_clear()
    try:
        storage = deps.get_storage()
    finally:
        get_settings.cache_clear()
        deps.get_storage.cache_clear()

    assert isinstance(storage, LocalStorage)
    assert Path(storage.where("")) == tmp_path
