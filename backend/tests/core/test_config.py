"""Configuración leída del entorno o de .env (tarea 2.1)."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides):
    values = {
        "postgres_user": "insightflow",
        "postgres_password": "secreto",
        "postgres_db": "insightflow",
        "postgres_test_db": "insightflow_test",
        "postgres_host": "localhost",
        "postgres_port": 5432,
    }
    values.update(overrides)
    # _env_file=None: el test no depende del .env de quien lo ejecute.
    return Settings(_env_file=None, **values)


def test_database_url_points_to_the_main_database():
    url = make_settings().database_url
    assert url.render_as_string(hide_password=False) == (
        "postgresql+psycopg://insightflow:secreto@localhost:5432/insightflow")


def test_test_database_url_points_to_the_test_database():
    assert make_settings().test_database_url.database == "insightflow_test"


def test_password_with_special_characters_is_escaped_in_the_url():
    url = make_settings(postgres_password="p@ss:w/rd").database_url
    assert url.password == "p@ss:w/rd"
    assert "p%40ss%3Aw%2Frd" in url.render_as_string(hide_password=False)


def test_password_is_not_shown_when_printing_the_settings():
    settings = make_settings(postgres_password="secreto")
    assert "secreto" not in repr(settings)
    assert "secreto" not in str(settings.database_url)


def test_test_database_must_differ_from_the_main_one():
    # Los tests borran y crean tablas: nunca deben apuntar a la base de datos de trabajo.
    with pytest.raises(ValidationError, match="distinta"):
        make_settings(postgres_test_db="insightflow")


def test_missing_password_is_an_error(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    values = {"postgres_user": "u", "postgres_db": "a", "postgres_test_db": "b"}
    with pytest.raises(ValidationError, match="postgres_password"):
        Settings(_env_file=None, **values)


def test_original_files_are_stored_outside_the_code_by_default():
    # D15: los archivos importados van a storage/ en la raíz del proyecto, fuera de Git.
    from app.core.config import ROOT_DIR
    assert make_settings().storage_dir == ROOT_DIR / "storage"


def test_storage_dir_can_be_changed(tmp_path):
    assert make_settings(storage_dir=tmp_path).storage_dir == tmp_path


def test_the_app_can_be_told_to_work_on_the_test_database():
    # Lo usan las pruebas de punta a punta (T34): la API y el trabajador de verdad,
    # sobre la base de datos de tests y nunca sobre la de trabajo.
    settings = make_settings(use_test_database=True)
    assert settings.database_url.database == "insightflow_test"


def test_by_default_the_app_works_on_the_main_database():
    assert make_settings().use_test_database is False
