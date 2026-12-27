"""Configuración leída del entorno o de .env (tarea 2.1)."""

import pytest
from cryptography.fernet import Fernet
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


# --- Verificación en dos pasos (D95) ---------------------------------------------

def test_without_a_two_factor_key_the_app_starts_and_does_not_offer_it():
    assert make_settings().two_factor_key is None
    assert make_settings(two_factor_key="").two_factor_key is None


def test_the_two_factor_key_is_the_one_the_documented_command_makes():
    key = Fernet.generate_key().decode()
    assert make_settings(two_factor_key=key).two_factor_key.get_secret_value() == key
    assert key not in repr(make_settings(two_factor_key=key))


@pytest.mark.parametrize("key", ["corta", "x" * 44, "clave que no es base64: ñ"])
def test_a_wrong_two_factor_key_stops_the_app_and_says_why(key):
    with pytest.raises(ValidationError, match="TWO_FACTOR_KEY no es una clave válida") as error:
        make_settings(two_factor_key=key)
    assert key not in str(error.value) and "secreto" not in str(error.value)


# --- Registro abierto (D94) --------------------------------------------------------

def test_the_signup_is_closed_by_default():
    assert make_settings().signup_enabled is False


def test_the_signup_needs_mail_or_the_app_does_not_start():
    with pytest.raises(ValidationError, match="SIGNUP_ENABLED=true hace falta el correo"):
        make_settings(signup_enabled=True)


def test_with_mail_the_signup_can_be_opened(tmp_path):
    assert make_settings(signup_enabled=True, mail_dir=tmp_path).signup_enabled
    assert make_settings(signup_enabled=True, smtp_host="smtp.example", mail_from="a@b.example").signup_enabled
