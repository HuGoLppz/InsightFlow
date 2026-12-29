"""Errores de validación (422) en español y para el usuario (entrada 47).

Pydantic escribe sus mensajes en inglés y antepone «Value error, » a los
propios. La API los reescribe: «Campo: qué pasa.», con el nombre del campo en
español. La forma de la respuesta es la de FastAPI (detail con loc, type, msg).
"""

import pytest

from app.api.validation import readable_message

pytestmark = pytest.mark.db


def error(type_: str, loc=("body", "name"), msg="message in English", **ctx):
    return {"type": type_, "loc": loc, "msg": msg, "ctx": ctx}


@pytest.mark.parametrize(("raw", "expected"), [
    (error("missing"), "Falta «Nombre»."),
    (error("string_too_short", min_length=1), "Nombre: no puede estar en blanco."),
    (error("string_too_short", min_length=3), "Nombre: tiene que tener al menos 3 caracteres."),
    (error("string_too_long", max_length=200), "Nombre: admite como mucho 200 caracteres."),
    (error("value_error", loc=("body", "timezone"),
           msg="Value error, zona horaria desconocida: Madrid. Elige una de la lista"),
     "Zona horaria desconocida: Madrid. Elige una de la lista."),
    (error("uuid_parsing", loc=("path", "company_id")), "Empresa: no es un identificador válido."),
    (error("int_parsing", loc=("query", "limit")), "Límite: tiene que ser un número entero."),
    (error("greater_than_equal", loc=("query", "limit"), ge=1), "Límite: tiene que ser como mínimo 1."),
    (error("less_than_equal", loc=("query", "limit"), le=200), "Límite: tiene que ser como máximo 200."),
    (error("date_from_datetime_parsing", loc=("query", "date_from")),
     "Desde: no es una fecha válida; usa el formato AAAA-MM-DD."),
    (error("literal_error", loc=("query", "granularity"), expected="'day', 'week' or 'month'"),
     "Agrupación: tiene que ser uno de estos valores: 'day', 'week' o 'month'."),
    (error("json_invalid", loc=("body", 12)), "La petición no es un JSON válido."),
    (error("some_new_pydantic_type", loc=("body", "columns", "transaction_date")),
     "columns.transaction_date: el valor no es válido."),
])
def test_each_error_is_explained_in_spanish(raw, expected):
    assert readable_message(raw) == expected


def test_a_blank_company_name_is_explained_in_spanish(client, dev_user):
    response = client.post("/companies", json={"name": "   "})

    assert response.status_code == 422
    [detail] = response.json()["detail"]
    assert detail["msg"] == "Nombre: no puede estar en blanco."
    assert detail["loc"] == ["body", "name"]          # La forma de FastAPI se mantiene.


def test_our_own_messages_lose_the_pydantic_prefix(client, dev_user):
    response = client.post("/companies", json={"name": "Tienda", "timezone": "Madrid"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == (
        "Zona horaria desconocida: Madrid. Elige una de la lista, como Europe/Madrid.")


def test_a_missing_field_says_which_one(client, dev_user):
    response = client.post("/companies", json={})

    assert response.json()["detail"][0]["msg"] == "Falta «Nombre»."
