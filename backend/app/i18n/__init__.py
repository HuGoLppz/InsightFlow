"""Idiomas de la API, los correos y las descargas (D119): español, inglés y francés.

El texto español es la clave. `_("Ventas netas")` da el texto en el idioma de ahora; los
diccionarios están en en/*.json y fr/*.json. Sin traducción sale el español, pero eso solo
pasa si no se mira el comprobador (scripts/check_i18n.py, tests/test_i18n.py).

- `_()`: un texto que se enseña ya. Con datos: `_("Falta «{field}».", field=…)`.
- `_n()`: uno que cambia con una cantidad: `_n("{n} día", "{n} días", 3)`.
- `N_()`: solo marca una constante del módulo, que se traduce al usarla: `_(LAST_OWNER)`.
- `texts()`: un diccionario entero de textos del módulo, como las definiciones.
- `msg()` y `msg_n()`: un texto que se guarda en la base de datos, o que se escribe sin saber
  aún quién lo leerá. Se guarda con `dump` y se enseña, en el idioma de quien lee, con `render`.

El idioma de ahora: el de la persona que ha entrado o, sin sesión, el de la cabecera
Accept-Language (LanguageMiddleware y get_current_user). Fuera de una petición, español,
salvo dentro de `with use(idioma)`. Guía y glosario: docs/I18N.md.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, get_args

from pydantic import BeforeValidator

Language = Literal["es", "en", "fr"]
LANGUAGES: tuple[str, ...] = get_args(Language)
DEFAULT = "es"

FOLDER = Path(__file__).resolve().parent


# --- El idioma de ahora ------------------------------------------------------------------

class _Current:
    """Una caja con el idioma, y no el idioma suelto: FastAPI ejecuta cada dependencia y cada
    endpoint en otro hilo, con una copia del contexto. Un cambio en la copia se perdería; uno
    dentro de la caja, que comparten todas, no."""
    __slots__ = ("language",)

    def __init__(self, language: str) -> None:
        self.language = language


_current: ContextVar[_Current | None] = ContextVar("language", default=None)


def language() -> str:
    found = _current.get()
    return found.language if found else DEFAULT


@contextmanager
def use(chosen: str | None) -> Iterator[None]:
    """Lo de dentro, en ese idioma; con None o uno desconocido, en español."""
    token = _current.set(_Current(chosen if chosen in LANGUAGES else DEFAULT))
    try:
        yield
    finally:
        _current.reset(token)


def adopt(chosen: str | None) -> None:
    """Lo que queda de la petición, en el idioma de la persona. Sin petición o sin idioma, nada."""
    found = _current.get()
    if found is not None and chosen in LANGUAGES:
        found.language = chosen


def from_header(accept_language: str) -> str:
    """El primero de los que prefiere el navegador que tenemos; si ninguno, español."""
    wanted = []
    for position, part in enumerate(accept_language[:500].split(",")):
        tag, _sep, quality = part.partition(";")
        try:
            weight = float(quality.strip().removeprefix("q=")) if quality.strip() else 1.0
        except ValueError:
            continue
        name = tag.strip().lower().split("-")[0]
        if name in LANGUAGES and weight > 0:
            wanted.append((-weight, position, name))
    return min(wanted)[2] if wanted else DEFAULT


# --- Los textos --------------------------------------------------------------------------

_VARIABLE = re.compile(r"\{(\w+)\}")
# «Orden@@de una lista»: dos usos del mismo texto español que en otro idioma no se dicen igual.
_CONTEXT = "@@"


@lru_cache
def catalog(lang: str) -> dict[str, str | dict[str, str]]:
    """Todos los textos de un idioma: la suma de sus archivos."""
    found: dict[str, str | dict[str, str]] = {}
    for path in sorted((FOLDER / lang).glob("*.json")):
        found.update(json.loads(path.read_text(encoding="utf-8")))
    return found


def _fill(text: str, params: Mapping[str, Any]) -> str:
    # Una sola pasada: lo que traiga un dato (un nombre con llaves) no se vuelve a mirar.
    return _VARIABLE.sub(lambda m: str(render(params[m[1]])) if m[1] in params else m[0], text)


def _(text: str, /, **params: Any) -> str:
    entry = catalog(language()).get(text) if language() != DEFAULT else None
    return _fill(entry if isinstance(entry, str) else text.partition(_CONTEXT)[0], params)


def _n(one: str, other: str, n: int, /, **params: Any) -> str:
    """El texto para esa cantidad. `{n}` la escribe con los miles separados. La clave de la
    traducción es la forma del plural, y su valor, {"one": …, "other": …}."""
    lang = language()
    singular = abs(n) < 2 if lang == "fr" else n == 1        # En francés, 0 es singular.
    entry = catalog(lang).get(other) if lang != DEFAULT else None
    if isinstance(entry, dict):
        text = entry["one"] if singular else entry["other"]
    else:
        text = (one if n == 1 else other).partition(_CONTEXT)[0]
    return _fill(text, {"n": number(n, 0), **params})


def N_(text: str) -> str:
    """Marca un texto que se traduce después, con `_()`."""
    return text


class texts(Mapping[Any, str]):
    """Textos del módulo por su nombre: cada uno sale en el idioma de quien lo pide."""

    def __init__(self, values: Mapping[Any, str], **params: Any) -> None:
        self._values, self._params = dict(values), params

    def __getitem__(self, name: Any) -> str:
        return _(self._values[name], **self._params)

    def __iter__(self) -> Iterator:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __or__(self, others: Mapping) -> dict:
        return {**self, **others}

    def __ror__(self, others: Mapping) -> dict:
        return {**others, **self}


# --- Los que se guardan ------------------------------------------------------------------

class Message(str):
    """Un texto ya escrito en español que recuerda cómo se hizo, para decirlo en otro idioma.

    Es un `str` corriente para todo lo demás. `str()` no lo estropea, ni siquiera el `str(exc)`
    de una excepción que lo lleve; un f-string sí: se compone con otro `msg("… {detail}")`."""
    text: str
    one: str | None
    params: dict[str, Any]

    def __new__(cls, text: str, params: dict[str, Any], one: str | None = None) -> Message:
        with use(DEFAULT):
            self = super().__new__(cls, _say(text, params, one))
        self.text, self.one, self.params = text, one, params
        return self

    def __str__(self) -> str:
        return self

    def __reduce__(self):
        return Message, (self.text, self.params, self.one)


def _say(text: str, params: dict[str, Any], one: str | None) -> str:
    if one is None:
        return _(text, **params)
    return _n(one, text, params["n"], **{name: value for name, value in params.items() if name != "n"})


def msg(text: str, /, **params: Any) -> Message:
    return Message(text, params)


def msg_n(one: str, other: str, n: int, /, **params: Any) -> Message:
    return Message(other, {"n": n, **params}, one)


def render(value: Any) -> Any:
    """Un `Message`, en el idioma de ahora. Cualquier otra cosa, tal cual."""
    if not isinstance(value, Message):
        return value
    return _say(value.text, value.params, value.one)


def dump(value: str | None) -> dict | None:
    """Lo que se guarda, junto al texto en español, para poder decirlo en otro idioma. None si
    el texto no es un `Message`: siempre se leerá en español."""
    if not isinstance(value, Message):
        return None
    params = {name: dump(item) if isinstance(item, Message)
              else item if isinstance(item, int) else str(item)
              for name, item in value.params.items()}
    return {"text": value.text, "params": params} | ({"one": value.one} if value.one else {})


# Textos ya guardados que después se han dicho de otra forma: {plural de antes: (singular y
# plural de ahora)}. Así, lo guardado antes también se lee bien, y en los tres idiomas.
RENAMED = {
    "{n} líneas sin cliente: se importan, pero no participan en los análisis por cliente ni en "
    "RFM.": (
        "{n} línea sin cliente: se importa, pero no participa en los análisis por cliente.",
        "{n} líneas sin cliente: se importan, pero no participan en los análisis por cliente."),
}


def load(saved: dict | None, written: str | None) -> str | None:
    """Lo contrario de `dump`. Sin nada guardado (lo de antes de D119), el texto tal cual."""
    if saved is None:
        return written
    params = {name: load(item, "") if isinstance(item, dict) else item
              for name, item in saved["params"].items()}
    one, text = RENAMED.get(saved["text"], (saved.get("one"), saved["text"]))
    return Message(text, params, one)


# Para los campos de una respuesta que pueden traer un `Message`. No cambia el contrato.
Translated = Annotated[str, BeforeValidator(render)]


# --- Cifras y fechas ---------------------------------------------------------------------

_SEPARATORS = {"es": ".,", "en": ",.", "fr": "\u202f,"}       # De miles y de decimales.
_MONTHS = {
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
           "septiembre", "octubre", "noviembre", "diciembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"),
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
           "septembre", "octobre", "novembre", "décembre"),
}


def number(value: Decimal | int, decimals: int = 0) -> str:
    """12.345,60 · 12,345.60 · 12 345,60. Los mismos decimales en los tres."""
    thousands, point = _SEPARATORS[language()]
    return f"{Decimal(value):,.{decimals}f}".translate(str.maketrans({",": thousands, ".": point}))


def money(value: Decimal | int, currency: str, decimals: int = 2) -> str:
    """12.345,60 EUR · EUR 12,345.60 · 12 345,60 EUR, como en la aplicación."""
    amount = number(value, decimals)
    return f"{currency} {amount}" if language() == "en" else f"{amount} {currency}"


def percent(value: Decimal | int, decimals: int = 1) -> str:
    return number(value, decimals) + ("%" if language() == "en" else " %")


def day(value: date) -> str:
    """31/12/2026: igual en los tres (en inglés, el orden británico)."""
    return f"{value:%d/%m/%Y}"


def month(value: date) -> str:
    """noviembre de 2026 · November 2026 · novembre 2026."""
    joint = " de " if language() == "es" else " "
    return f"{_MONTHS[language()][value.month - 1]}{joint}{value.year}"


def decimal_point() -> str:
    """El de los números de un CSV en este idioma."""
    return _SEPARATORS[language()][1]


def csv_delimiter() -> str:
    """El que espera Excel en este idioma: «;» donde la coma es la de los decimales."""
    return "," if language() == "en" else ";"
