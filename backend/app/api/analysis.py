"""Lo común a los endpoints de los análisis: el filtro por lugar (D67), tienda, canal, vendedor,
proveedor y marca (D80 y D105), las respuestas guardadas (D68) y los errores de los parámetros."""

from collections.abc import Callable
from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from app.i18n import _, render
from app.api.deps import CompanyAccessDep, SessionDep
from app.services import indicators, saved_results
from app.services.compare import Compare
from app.services.indicators import Comparison, Granularity
from app.services.places import Place

# Un gráfico con más puntos no se lee; además limita el coste de la consulta.
MAX_POINTS = 1000


def or_422(compute):
    """Un ValueError del servicio (periodo al revés, clave no válida…) es un 422."""
    try:
        return compute()
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, render(str(exc))) from None


def check_points(date_from: date, date_to: date, granularity: Granularity) -> None:
    """Una serie con más de MAX_POINTS puntos se rechaza con 422: no se lee y cuesta más."""
    or_422(lambda: indicators.check_period(date_from, date_to))
    if len(indicators.period_starts(date_from, date_to, granularity)) > MAX_POINTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            _("el periodo tiene más de {points} puntos con esta granularidad: "
                              "agrupa por semana o por mes, o acorta el periodo", points=MAX_POINTS))


def get_place(country: str | None = None, region: str | None = None, store: str | None = None,
              channel: str | None = None, seller: str | None = None,
              supplier: str | None = None, brand: str | None = None,
              payment_method: str | None = None) -> Place:
    """`country`: la `key` de un país de GET …/countries; sin él, todos. `region`: la `key`
    de una región de ese país, de GET …/regions; sin ella, todo el país. `store`, `channel`,
    `seller`, `supplier`, `brand` y `payment_method`: la `key` de uno de sus valores, de GET …/origins/values."""
    return or_422(lambda: Place(country, region, store, channel, seller, supplier,
                                brand, payment_method))


PlaceDep = Annotated[Place, Depends(get_place)]


def get_compare(compare: Comparison | None = None, compare_from: date | None = None,
                compare_to: date | None = None) -> Compare | None:
    """`compare`: con qué se compara cada fila (D120): `previous`, el periodo anterior; `year`, las
    mismas fechas del año anterior; `custom`, las de `compare_from` a `compare_to`. Sin él, con nada."""
    return None if compare is None else Compare(compare, compare_from, compare_to)


CompareDep = Annotated[Compare | None, Depends(get_compare)]


class SavedResponses:
    """Las respuestas de los análisis que recorren las líneas, para no repetir el cálculo."""

    def __init__(self, request: Request, access: CompanyAccessDep, session: SessionDep) -> None:
        self._access, self._session = access, session
        # La petición entera, con todos sus parámetros: así no se puede olvidar ninguno. Los
        # que se repiten (varios productos) conservan su orden, que es el de la respuesta.
        params = sorted(request.query_params.multi_items(), key=lambda item: item[0])
        self._request = repr((request.url.path, params))

    def respond(self, build: Callable[[], BaseModel]) -> Response:
        """La respuesta guardada o la que haga `build`. Un ValueError suyo es un 422."""
        body = or_422(lambda: saved_results.get(self._session, self._access, self._request,
                                                lambda: build().model_dump_json()))
        return Response(body, media_type="application/json")


SavedDep = Annotated[SavedResponses, Depends()]
