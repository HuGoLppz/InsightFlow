"""Los idiomas de la API (D119): qué idioma toca, cómo se traduce y que no falte nada."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import date
from decimal import Decimal

import pytest

from app import i18n
from app.i18n import N_, _, _n, dump, from_header, load, msg, msg_n, render, texts, use
from app.services.errors import NotFound
from scripts import check_i18n


@pytest.fixture
def words(monkeypatch):
    """Unos diccionarios de mentira, para no depender de los de verdad."""
    fake = {"en": {"Hola, {name}": "Hello, {name}", "{n} días": {"one": "{n} day", "other": "{n} days"},
                   "Orden@@lista": "Sort order", "Orden@@compra": "Order", "falta {what}": "{what} is missing",
                   "la fecha": "the date"},
            "fr": {"{n} días": {"one": "{n} jour", "other": "{n} jours"}}}
    monkeypatch.setattr(i18n, "catalog", lambda lang: fake[lang])


@pytest.mark.parametrize("header, expected", [
    ("", "es"), ("en-GB,en;q=0.9", "en"), ("fr-CA", "fr"), ("de-DE,de;q=0.9", "es"),
    ("de, en;q=0.5, fr;q=0.8", "fr"), ("ca,es;q=0.9,en;q=0.8", "es"), ("*", "es"),
    ("en;q=0", "es"), ("en;q=mucho, fr", "fr"), ("EN", "en")])
def test_the_language_is_the_first_one_the_browser_prefers_among_ours(header, expected):
    assert from_header(header) == expected


def test_outside_a_request_everything_is_in_spanish():
    assert i18n.language() == "es"
    i18n.adopt("en")            # Sin petición no hay nada que cambiar.
    assert i18n.language() == "es"


def test_the_language_chosen_in_another_thread_of_the_request_reaches_the_rest():
    # Como hace FastAPI con las dependencias síncronas: otro hilo, con una copia del contexto.
    with use("es"), ThreadPoolExecutor(1) as pool:
        pool.submit(copy_context().run, i18n.adopt, "fr").result()
        assert i18n.language() == "fr"
    assert i18n.language() == "es"


def test_a_text_is_translated_with_its_data(words):
    assert _("Hola, {name}", name="Ana {name}") == "Hola, Ana {name}"
    with use("en"):
        assert _("Hola, {name}", name="Ana {name}") == "Hello, Ana {name}"
    with use("fr"):
        assert _("Hola, {name}", name="Ana") == "Hola, Ana"       # Sin traducir, en español.


def test_each_language_has_its_plurals(words):
    def said(n):
        return _n("{n} día", "{n} días", n)
    assert [said(0), said(1), said(1234)] == ["0 días", "1 día", "1.234 días"]
    with use("en"):
        assert [said(0), said(1), said(1234)] == ["0 days", "1 day", "1,234 days"]
    with use("fr"):
        assert [said(0), said(1), said(2)] == ["0 jour", "1 jour", "2 jours"]


def test_one_spanish_text_can_have_two_translations(words):
    assert _("Orden@@lista") == "Orden"
    with use("en"):
        assert (_("Orden@@lista"), _("Orden@@compra")) == ("Sort order", "Order")


def test_a_dictionary_of_texts_is_translated_when_it_is_read(words):
    names = texts({"field": "la fecha"})
    with use("en"):
        assert names["field"] == "the date"
        assert dict(names) == {"field": "the date"}
        assert names | {"b": "x"} == {"field": "the date", "b": "x"} == {"b": "x"} | names


def test_a_saved_text_is_read_in_the_language_of_who_reads_it(words):
    written = msg("falta {what}", what=msg("la fecha"))
    assert written == "falta la fecha"
    assert str(NotFound(written)) == "falta la fecha"

    saved = json.loads(json.dumps(dump(str(NotFound(written)))))
    found = load(saved, "falta la fecha")
    assert found == "falta la fecha"
    with use("en"):
        assert render(found) == "the date is missing"
        assert found == "falta la fecha"        # Lo guardado no cambia con quien lo mira.


def test_a_saved_plural_keeps_its_number(words):
    saved = dump(msg_n("{n} día", "{n} días", 1))
    with use("en"):
        assert render(load(saved, "")) == "1 day"


def test_a_saved_text_that_is_now_said_otherwise_reads_as_the_new_one():
    """«RFM» estaba en las cargas ya hechas: también ellas se leen sin él, en los tres idiomas."""
    saved = {"text": "{n} líneas sin cliente: se importan, pero no participan en los análisis por "
                     "cliente ni en RFM.",
             "one": "{n} línea sin cliente: se importa, pero no participa en los análisis por "
                    "cliente ni en RFM.", "params": {"n": 2}}

    message = i18n.load(saved, "escrito antes")

    assert message == ("2 líneas sin cliente: se importan, pero no participan en los análisis por "
                       "cliente.")
    for language in ("en", "fr"):
        with i18n.use(language):
            said = i18n.render(message)
            assert "RFM" not in said and "cliente:" not in said


def test_what_was_saved_before_the_languages_stays_as_it_was():
    assert dump("texto de antes") is None
    assert load(None, "texto de antes") == "texto de antes"
    assert render(None) is None


@pytest.mark.parametrize("language, amount, share, month, field", [
    ("es", "12.345,60 EUR", "85,0 %", "agosto de 2026", "1,5"),
    ("en", "EUR 12,345.60", "85.0%", "August 2026", "1.5"),
    ("fr", "12\u202f345,60 EUR", "85,0 %", "août 2026", "1,5")])
def test_figures_and_dates_are_written_as_in_each_language(language, amount, share, month, field):
    with use(language):
        assert i18n.money(Decimal("12345.6"), "EUR") == amount
        assert i18n.percent(Decimal("85")) == share
        assert i18n.month(date(2026, 8, 1)) == month
        assert i18n.number(Decimal("1.5"), 1) == field


# --- El comprobador ----------------------------------------------------------------------

def test_every_visible_text_is_translated_into_the_three_languages():
    """Si falla: «python scripts/check_i18n.py» desde backend/. Cómo se arregla, en docs/I18N.md."""
    assert check_i18n.problems() == []


def _found(tmp_path, source: str) -> list[str]:
    file = tmp_path / "x.py"
    file.write_text(source, encoding="utf-8")
    return [problem.split(": ", 1)[1] for problem in check_i18n.loose_texts(file, "x.py", set())]


@pytest.mark.parametrize("source", [
    'raise ValueError("la contraseña no puede estar vacía")',
    'NAMES = {"a": "Propietario"}',
    'x = f"faltan {n} filas"',
    'x = "Moneda"'])
def test_the_checker_sees_a_text_that_nobody_translates(tmp_path, source):
    assert len(_found(tmp_path, source)) == 1


@pytest.mark.parametrize("source", [
    '"""Un comentario del módulo."""',
    'def f():\n    """Qué hace."""\n    return _("la contraseña no puede estar vacía")',
    'NAME = N_("Propietario")', 'NAMES = texts({"a": "Propietario"})',
    'logger.warning("No se ha podido enviar: %s", exc)',
    'x = msg_n("{n} fila", "{n} filas", n)', 'x = "net_sales"', 'x = "SELECT 1 FROM users"'])
def test_the_checker_leaves_alone_what_nobody_reads_or_is_already_marked(tmp_path, source):
    assert _found(tmp_path, source) == []


@pytest.mark.parametrize("source, problem", [
    ('NAME = _("Propietario")', "se traduce al importar"),
    ('def f(x):\n    return _(f"falta {x}")', "con {variables}"),
    ('def f():\n    a, _ = g()\n    return _("Total")', "«_» también es una variable")])
def test_the_checker_sees_a_translation_that_would_not_work(tmp_path, source, problem):
    found = _found(tmp_path, source)
    assert len(found) == 1 and problem in found[0]


def test_the_checker_compares_the_variables_and_the_plurals():
    used = {"falta {field}": "x.py:1", "{n} días": "x.py:2"}
    wrong = {"falta {field}": "{campo} is missing", "{n} días": "{n} days", "sobra": "spare"}
    found = check_i18n.wrong_translations("en", {"a.json": wrong}, used, plurals={"{n} días"})
    assert len(found) == 3
    right = {"falta {field}": "{field} is missing", "{n} días": {"one": "{n} day", "other": "{n} days"}}
    assert check_i18n.wrong_translations("en", {"a.json": right}, used, plurals={"{n} días"}) == []
    assert "falta" in check_i18n.wrong_translations("en", {}, used, plurals=set())[0]


def test_the_same_text_is_said_the_same_way_in_every_file():
    found = check_i18n.wrong_translations(
        "en", {"a.json": {"Pedido": "Order"}, "b.json": {"Pedido": "Purchase"}}, {"Pedido": "x.py:1"},
        plurals=set())
    assert len(found) == 1 and "@@" in found[0]


def test_the_marks_are_the_real_functions():
    assert {N_.__name__, _.__name__, _n.__name__, msg.__name__, msg_n.__name__} <= check_i18n.MARKS
