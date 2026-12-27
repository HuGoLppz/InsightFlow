"""Lo que la pantalla «Productos» enseña además de la lista: grupos A, B y C (D82), los
que se están parando (D83) y los que se compran juntos (D84)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.baskets import TogetherOut
from app.schemas.product_abc import ProductGroupsOut
from app.schemas.product_stopping import StoppingPageOut, StoppingProductOut
from app.models import CodeKind
from app.services import baskets, merges, product_abc, product_stopping
from app.services.pagination import Direction
from app.services.product_stopping import StoppingOrder

router = APIRouter(prefix="/companies/{company_id}/products", tags=["productos"])


@router.get("/groups", response_model=ProductGroupsOut)
def get_groups(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
               session: SessionDep, place: PlaceDep, saved: SavedDep):
    """Cuántos productos y qué parte de las ventas tiene cada grupo (A, B y C)."""
    def build() -> ProductGroupsOut:
        result = product_abc.summary(session, access=access, currency=currency,
                                     date_from=date_from, date_to=date_to, place=place)
        return ProductGroupsOut(**asdict(result), definitions=product_abc.DEFINITIONS)
    return saved.respond(build)


@router.get("/stopping", response_model=StoppingPageOut)
def list_stopping(currency: str, access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                  saved: SavedDep, limit: Annotated[int, Query(ge=1, le=500)] = 20,
                  cursor: str | None = None, order: StoppingOrder = StoppingOrder.NET_SALES,
                  direction: Direction | None = None):
    """Los productos que se están parando, por páginas. Mira toda la historia."""
    def build() -> StoppingPageOut:
        page = product_stopping.products(
            session, access=access, currency=currency, place=place, limit=limit, after=cursor,
            order=order, direction=direction)
        return StoppingPageOut(
            last_day=page.last_day, total=page.total, next_cursor=page.next_cursor,
            items=[StoppingProductOut.model_validate(item) for item in page.items],
            definitions=product_stopping.DEFINITIONS)
    return saved.respond(build)


@router.get("/together", response_model=TogetherOut)
def get_together(currency: str, product: str, date_from: date, date_to: date,
                 access: CompanyAccessDep, session: SessionDep, place: PlaceDep, saved: SavedDep):
    """Los productos que van en los mismos pedidos que `product` (20 o más), por *lift*."""
    def build() -> TogetherOut:
        main = merges.main_code(session, access, CodeKind.PRODUCT, product)     # D118.
        result = baskets.together(session, access=access, currency=currency, product_ref=main,
                                  date_from=date_from, date_to=date_to, place=place)
        return TogetherOut(**asdict(result), definitions=baskets.DEFINITIONS)
    return saved.respond(build)
