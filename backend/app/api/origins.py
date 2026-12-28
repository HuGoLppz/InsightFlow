"""Endpoints de ventas por tienda, canal, vendedor (D80), proveedor y marca (D105)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import CompareDep, PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.origins import OriginsOut, OriginValuesOut
from app.services import margins, origins
from app.services.places import Dimension

router = APIRouter(prefix="/companies/{company_id}/origins",
                   tags=["tiendas, marcas y pagos"])


@router.get("", response_model=OriginsOut)
def list_origins(dimension: Dimension, date_from: date, date_to: date, access: CompanyAccessDep,
                 session: SessionDep, place: PlaceDep, saved: SavedDep, compare: CompareDep = None):
    """Ventas netas, peso, pedidos, unidades, importe medio y clientes de cada tienda, canal,
    vendedor, proveedor, marca o forma de pago del periodo, por moneda, de más a menos ventas."""
    def build() -> OriginsOut:
        result = origins.summary(session, access=access, dimension=dimension, date_from=date_from,
                                 date_to=date_to, place=place, compare=compare)
        return OriginsOut(**asdict(result), definitions=origins.definitions(dimension)
                          | margins.definitions(any(b.margin for b in result.by_currency)))
    return saved.respond(build)


@router.get("/values", response_model=OriginValuesOut)
def list_values(access: CompanyAccessDep, session: SessionDep, saved: SavedDep):
    """Qué dimensiones tienen datos en la empresa, en cualquier fecha, y sus valores, para
    elegir el filtro. Vacía si ningún archivo trae ninguna."""
    def build() -> OriginValuesOut:
        return OriginValuesOut(dimensions=[asdict(found) for found
                                           in origins.values(session, access=access)])
    return saved.respond(build)
