"""Países y regiones: sus claves y el filtro de los análisis (D36, D56 y D67).

Un país se identifica por su código ISO 3166-1 o, sin él, por el texto del archivo;
una región, por su texto dentro de su país. Las claves que da la API sirven también
para filtrar cualquier análisis:

    «IE»                     código ISO
    «label:Channel Islands»  sin código ISO: el texto tal como venía
    «none»                   sin país (o, en una región, sin región)

Con filtro, cada análisis se calcula solo con las líneas de ese lugar (D67).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, func, literal_column

from app.models import SalesLine

NO_COUNTRY = NO_TEXT = "none"
_LABEL = "label:"
_WRONG_COUNTRY = "el país no es válido: usa una clave de la lista de países"


# --- Textos libres del archivo: categorías y regiones (D55 y D56) -----------------

def text_key(column):
    """El texto sin distinguir mayúsculas ni espacios sobrantes: lo que se agrupa junto (D55)."""
    # Constantes y no parámetros: la expresión se repite en SELECT y en GROUP BY.
    one_space = func.regexp_replace(column, literal_column(r"'\s+'"), literal_column("' '"),
                                    literal_column("'g'"))
    return func.lower(func.btrim(one_space))


def group_key(text: str | None) -> str:
    """La clave de la API de un grupo: «label:<texto agrupado>», o «none» si no hay texto."""
    return NO_TEXT if text is None else _LABEL + text


def group_text(key: str, message: str) -> str | None:
    """El texto agrupado de una clave de la API; None es «sin texto». `message`, si no vale."""
    if key == NO_TEXT:
        return None
    text = key.removeprefix(_LABEL)
    if not key.startswith(_LABEL) or not text:
        raise ValueError(message)
    return text


# --- Países y regiones ------------------------------------------------------------

def country_key(code: str | None, label: str | None) -> str:
    if code:
        return code
    return _LABEL + label if label else NO_COUNTRY


def country_filter(key: str):
    """La condición de SQL de las líneas de un país, a partir de su clave."""
    if key == NO_COUNTRY:
        return SalesLine.country_code.is_(None) & SalesLine.country_label.is_(None)
    if key.startswith(_LABEL):
        label = key.removeprefix(_LABEL)
        if not label:
            raise ValueError(_WRONG_COUNTRY)
        return SalesLine.country_code.is_(None) & (SalesLine.country_label == label)
    if not key:
        raise ValueError(_WRONG_COUNTRY)
    return SalesLine.country_code == key


def region_filter(key: str):
    """La condición de SQL de las líneas de una región (sin la de su país), por su clave."""
    text = group_text(key, "la región no es válida: usa una clave de la lista de regiones")
    return SalesLine.region.is_(None) if text is None else text_key(SalesLine.region) == text


@dataclass(frozen=True, slots=True)
class Place:
    """El lugar al que se limita un análisis; vacío, todos. ValueError si no es válido."""
    country: str | None = None
    region: str | None = None

    def __post_init__(self) -> None:
        if self.region is not None and self.country is None:
            raise ValueError("para filtrar por región hay que indicar también su país")
        self._conditions()

    def __bool__(self) -> bool:
        return self.country is not None

    def _conditions(self) -> list:
        conditions = []
        if self.country is not None:
            conditions.append(country_filter(self.country))
        if self.region is not None:
            conditions.append(region_filter(self.region))
        return conditions

    def limit(self, lines: Select) -> Select:
        """Las líneas de la consulta que son de este lugar."""
        return lines.where(*self._conditions())


EVERYWHERE = Place()
