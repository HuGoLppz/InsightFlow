"""Buscador y detalle de un pedido (D87). El número de pedido va como parámetro: puede llevar «/»."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.search import OrderOut, SearchOut
from app.services import search

router = APIRouter(prefix="/companies/{company_id}", tags=["buscador"])


@router.get("/search", response_model=SearchOut)
def get_search(q: Annotated[str, Query(max_length=100)], access: CompanyAccessDep,
               session: SessionDep):
    """Hasta 5 clientes, 5 productos (por código o nombre) y 5 pedidos de ventas confirmadas."""
    return or_422(lambda: SearchOut.model_validate(search.search(session, access=access, q=q)))


@router.get("/orders", response_model=OrderOut)
def get_order(number: Annotated[str, Query(min_length=1)], access: CompanyAccessDep,
              session: SessionDep):
    """Un pedido: en cada carga que lo trae, su fecha, cliente, líneas y totales por moneda."""
    return OrderOut.model_validate(search.order(session, access=access, number=number))
