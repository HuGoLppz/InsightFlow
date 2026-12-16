"""Errores comunes del servicio.

La API los traduce a respuestas HTTP en un solo sitio (app/main.py), así que
cada operación solo tiene que lanzar el error adecuado:

- NotFound -> 404: lo pedido no existe en esta empresa.
- Conflict -> 409: la operación choca con datos que ya existen.
- AccessDenied (access.py) -> 403: el rol no permite la operación.
"""


class NotFound(LookupError):
    """Lo pedido no existe, o no pertenece a la empresa del acceso."""


class Conflict(Exception):
    """La operación choca con datos que ya existen."""
