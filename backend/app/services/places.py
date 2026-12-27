"""Países, regiones, tiendas, canales, vendedores, proveedores y marcas: sus claves y el filtro
de los análisis (D36, D56, D67, D80 y D105).

Un país se identifica por su código ISO 3166-1 o, sin él, por el texto del archivo;
una región, por su texto dentro de su país; una tienda, un canal, un vendedor, un proveedor o
una marca, solo por su texto. Las claves que da la API sirven también
para filtrar cualquier análisis:

    «IE»                     código ISO
    «label:Channel Islands»  sin código ISO: el texto tal como venía
    «none»                   sin país (o sin región, sin tienda…)

Con filtro, cada análisis se calcula solo con las líneas de ese lugar (D67). La tienda, el
canal, el vendedor, el proveedor y la marca no dependen entre sí ni del país: se pueden
combinar todos (D80 y D105).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import Select, func, literal_column

from app.i18n import N_, _
from app.models import SalesLine

NO_COUNTRY = NO_TEXT = "none"
_LABEL = "label:"
_WRONG_COUNTRY = N_("el país no es válido: usa una clave de la lista de países")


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
            raise ValueError(_(_WRONG_COUNTRY))
        return SalesLine.country_code.is_(None) & (SalesLine.country_label == label)
    if not key:
        raise ValueError(_(_WRONG_COUNTRY))
    return SalesLine.country_code == key


def region_filter(key: str):
    """La condición de SQL de las líneas de una región (sin la de su país), por su clave."""
    text = group_text(key, _("la región no es válida: usa una clave de la lista de regiones"))
    return SalesLine.region.is_(None) if text is None else text_key(SalesLine.region) == text


# --- Tienda, canal, vendedor (D80), proveedor, marca (D105) y pago (D106) -------------------------

class Dimension(StrEnum):
    """Un dato de cada venta por el que se compara y se filtra, además del país. El valor es el nombre de su columna,
    de su campo canónico y de su filtro."""
    STORE = "store"
    CHANNEL = "channel"
    SELLER = "seller"
    SUPPLIER = "supplier"
    BRAND = "brand"
    PAYMENT_METHOD = "payment_method"

    @property
    def column(self):
        return getattr(SalesLine, self.value)

    @property
    def label(self) -> str:
        return _(_DIMENSION_TEXTS[self][0])

    @property
    def missing(self) -> str:
        """Cómo se llama el grupo de las ventas sin ese dato."""
        return _(_DIMENSION_TEXTS[self][1])

    def matches(self, key: str):
        """La condición de SQL de las líneas de un valor, por su clave."""
        text = group_text(key, _(_DIMENSION_TEXTS[self][2]))
        return self.column.is_(None) if text is None else text_key(self.column) == text


_DIMENSION_TEXTS = {   # Nombre, grupo sin el dato y error de una clave que no vale.
    Dimension.STORE: (N_("Tienda"), N_("Sin tienda"),
        N_("la tienda no es válida: usa una clave de la lista de tiendas")),
    Dimension.CHANNEL: (N_("Canal"), N_("Sin canal"),
        N_("el canal no es válido: usa una clave de la lista de canales")),
    Dimension.SELLER: (N_("Vendedor"), N_("Sin vendedor"),
        N_("el vendedor no es válido: usa una clave de la lista de vendedores")),
    Dimension.SUPPLIER: (N_("Proveedor"), N_("Sin proveedor"),
        N_("el proveedor no es válido: usa una clave de la lista de proveedores")),
    Dimension.BRAND: (N_("Marca"), N_("Sin marca"),
        N_("la marca no es válida: usa una clave de la lista de marcas")),
    Dimension.PAYMENT_METHOD: (N_("Forma de pago"), N_("Sin forma de pago"),
        N_("la forma de pago no es válida: usa una clave de "
                                   "la lista de formas de pago")),
}


@dataclass(frozen=True, slots=True)
class Place:
    """El lugar al que se limita un análisis, y su tienda, vendedor, marca… (`Dimension`); vacío,
    todos. ValueError si no es válido."""
    country: str | None = None
    region: str | None = None
    store: str | None = None
    channel: str | None = None
    seller: str | None = None
    supplier: str | None = None
    brand: str | None = None
    payment_method: str | None = None

    def __post_init__(self) -> None:
        if self.region is not None and self.country is None:
            raise ValueError(_("para filtrar por región hay que indicar también su país"))
        self._conditions()

    def __bool__(self) -> bool:
        return bool(self._conditions())

    def origins(self) -> list[tuple[Dimension, str]]:
        """Las dimensiones elegidas (tienda, canal, marca…), con sus claves."""
        keys = [(dimension, getattr(self, dimension.value)) for dimension in Dimension]
        return [(dimension, key) for dimension, key in keys if key is not None]

    def _conditions(self) -> list:
        conditions = []
        if self.country is not None:
            conditions.append(country_filter(self.country))
        if self.region is not None:
            conditions.append(region_filter(self.region))
        conditions += [dimension.matches(key) for dimension, key in self.origins()]
        return conditions

    def limit(self, lines: Select) -> Select:
        """Las líneas de la consulta que son de este lugar."""
        return lines.where(*self._conditions())


EVERYWHERE = Place()
