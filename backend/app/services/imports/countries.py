"""Catálogo común de países ISO 3166-1 alfa-2.

Reconoce códigos alfa-2 y alfa-3 y nombres en inglés y en español, sin
distinguir mayúsculas, tildes ni espacios. Los datos vienen de `pycountry`,
que mantiene la norma ISO 3166 y sus traducciones.

Cada perfil puede añadir sus propias equivalencias (`country_codes`), que
tienen prioridad sobre este catálogo: por ejemplo, «EIRE» en Online Retail.
"""

from __future__ import annotations

import gettext
import re
import unicodedata
from functools import lru_cache

import pycountry

from app import i18n

# Abreviaturas frecuentes que no son códigos ISO.
_ALIASES = {
    "UK": "GB",
    "USA": "US",
    "EEUU": "US",
    "EE UU": "US",
}


def _normalize(label: str) -> str:
    """«  España » -> «ESPANA»; «EE.UU.» -> «EE UU»."""
    without_accents = "".join(
        ch for ch in unicodedata.normalize("NFKD", label) if not unicodedata.combining(ch)
    )
    cleaned = re.sub(r"[.\s]+", " ", without_accents).strip()
    return cleaned.upper()


@lru_cache
def _names(language: str) -> gettext.NullTranslations:
    return gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=[language])


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    spanish = _names("es")
    candidates: dict[str, set[str]] = {}

    def add(label: str | None, code: str) -> None:
        if label:
            candidates.setdefault(_normalize(label), set()).add(code)

    for country in pycountry.countries:
        code = country.alpha_2
        add(code, code)
        add(country.alpha_3, code)
        for attribute in ("name", "official_name", "common_name"):
            name = getattr(country, attribute, None)
            add(name, code)
            if name:
                add(spanish.gettext(name), code)
    for alias, code in _ALIASES.items():
        add(alias, code)

    # Un texto que corresponde a dos países no se resuelve: sería adivinar.
    return {key: next(iter(codes)) for key, codes in candidates.items() if len(codes) == 1}


def country_name(code: str) -> str:
    """El nombre de un código ISO 3166-1 alfa-2 en el idioma de ahora (D119); si no existe, el
    propio código."""
    country = pycountry.countries.get(alpha_2=code)
    if country is None:
        return code
    name = getattr(country, "common_name", country.name)
    language = i18n.language()
    return name if language == "en" else _names(language).gettext(name)


def lookup_country(label: str) -> str | None:
    """Código ISO 3166-1 alfa-2 del país, o None si no se reconoce."""
    return _index().get(_normalize(label))
