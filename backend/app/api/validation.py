"""Errores de validación (422) en español y para el usuario (entrada 47).

FastAPI responde a una petición mal formada con los mensajes de Pydantic, en
inglés, y con «Value error, » delante de los propios. Aquí se reescribe cada
mensaje como «Campo: qué pasa.», con el nombre del campo en español. Se
mantiene la forma de la respuesta (detail con loc, type y msg), así que el
contrato OpenAPI no cambia.

Solo cambia el texto, nunca qué se acepta o se rechaza.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# Nombre en pantalla de cada campo de la API. Uno que no esté aquí se muestra
# con su ruta (columns.transaction_date): así se ve que falta.
FIELD_LABELS = {
    "ids": "los avisos",
    "group": "Agrupar por",
    "figure": "Columnas",
    "sort": "Orden",
    "rows": "Filas",
    "offset": "Desde qué fila",
    "page_size": "Filas por página",
    "week_start": "el día en que empieza la semana",
    "sector": "el sector",
    "year_start_month": "el mes en que empieza el año",
    "name": "Nombre",
    "main_code": "Código principal",
    "other_code": "Otro código",
    "merge_id": "Unión",
    "total": "Total de tu programa",
    "includes_tax": "Con impuestos",
    "includes_shipping": "Con envíos",
    "after_returns": "Con las devoluciones restadas",
    "after_discounts": "Con los descuentos restados",
    "includes_other": "Con otros cargos",
    "snapshot_date": "Fecha de la foto",
    "options": "Columnas y formato",
    "coverage_days": "Días de cobertura",
    "snapshot_id": "Foto de existencias",
    "key_id": "Clave",
    "include_customers": "Incluir clientes",
    "timezone": "Zona horaria",
    "email": "Email",
    "password": "Contraseña",
    "current_password": "Contraseña actual",
    "new_password": "Contraseña nueva",
    "display_name": "Nombre",
    "token": "Enlace",
    "code": "Código",
    "challenge": "Inicio de sesión",
    "role": "Rol",
    "company_id": "Empresa",
    "screen": "Pantalla", "params": "Filtros", "shared": "Compartida", "view_id": "Vista",
    "text": "Texto", "note_id": "Nota",
    "kind": "Tipo",
    "batch_id": "Carga",
    "profile_id": "Perfil",
    "file": "Archivo",
    "definition": "Definición del perfil",
    "date_from": "Desde",
    "date_to": "Hasta",
    "granularity": "Agrupación",
    "currency": "Moneda",
    "segment": "Segmento",
    "level": "Nivel",
    "limit": "Límite",
    "cursor": "Página",
    "country": "País",
    "region": "Región",
    "store": "Tienda",
    "channel": "Canal",
    "seller": "Vendedor",
    "supplier": "Proveedor",
    "brand": "Marca",
    "payment_method": "Forma de pago",
    "dimension": "Dimensión",
    "month": "Mes", "year": "Año", "amounts": "Objetivos", "frequency": "Frecuencia",
    "category": "Categoría",
    "product_ref": "Producto",
    "customer": "Cliente", "compare": "Comparación",
    "compare_from": "Comparar desde", "compare_to": "Comparar hasta",
    "order": "Orden",
    "direction": "Sentido",
    "q": "Búsqueda", "number": "Número de pedido",
    "format": "Formato",
    "sheet_name": "Hoja",
    "encoding": "Codificación",
    "csv_delimiter": "Separador",
    "skip_rows": "Filas antes de la cabecera",
    "profile": "Perfil",
}

# Las partes de la petición, que no dicen nada al usuario.
_REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}


def _field(loc: Sequence[Any]) -> str:
    parts = [str(p) for p in loc if p not in _REQUEST_PARTS and not isinstance(p, int)]
    if len(parts) == 1 and parts[0] in FIELD_LABELS:
        return FIELD_LABELS[parts[0]]
    return ".".join(parts) or "Petición"


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if text.endswith((".", "?", "!")) else text + "."


def spanish_message(error: Mapping[str, Any]) -> str:
    kind = error.get("type", "")
    ctx = error.get("ctx") or {}
    field = _field(error.get("loc", ()))

    if kind == "value_error":
        # Mensajes propios de los validadores: ya están en español.
        return _sentence(str(error.get("msg", "")).removeprefix("Value error, "))
    if kind == "json_invalid":
        return "La petición no es un JSON válido."
    if kind == "missing":
        return f"Falta «{field}»."

    if kind == "string_too_short":
        problem = ("no puede estar en blanco" if ctx.get("min_length") == 1
                   else f"tiene que tener al menos {ctx.get('min_length')} caracteres")
    elif kind == "string_too_long":
        problem = f"admite como mucho {ctx.get('max_length')} caracteres"
    elif kind == "uuid_parsing" or kind == "uuid_type":
        problem = "no es un identificador válido"
    elif kind in ("int_parsing", "int_type", "int_from_float"):
        problem = "tiene que ser un número entero"
    elif kind in ("decimal_parsing", "float_parsing", "decimal_type", "float_type"):
        problem = "tiene que ser un número"
    elif kind in ("greater_than_equal", "greater_than"):
        problem = f"tiene que ser como mínimo {ctx.get('ge', ctx.get('gt'))}"
    elif kind in ("less_than_equal", "less_than"):
        problem = f"tiene que ser como máximo {ctx.get('le', ctx.get('lt'))}"
    elif kind.startswith(("date_", "datetime_")):
        problem = "no es una fecha válida; usa el formato AAAA-MM-DD"
    elif kind in ("literal_error", "enum"):
        # Pydantic une los valores en inglés: 'a', 'b' or 'c'.
        expected = str(ctx.get('expected')).replace(" or ", " o ")
        problem = f"tiene que ser uno de estos valores: {expected}"
    elif kind in ("string_type", "string_unicode"):
        problem = "tiene que ser un texto"
    elif kind in ("bool_parsing", "bool_type"):
        problem = "tiene que ser sí o no (true o false)"
    else:
        problem = "el valor no es válido"
    return f"{field}: {problem}."


async def validation_error_in_spanish(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{**error, "msg": spanish_message(error)} for error in exc.errors()]
    return JSONResponse({"detail": jsonable_encoder(errors)},
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)
