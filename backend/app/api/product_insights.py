"""Lo que la pantalla «Productos» enseña además de la lista: grupos A, B y C (D82)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.product_abc import ProductGroupsOut
from app.services import product_abc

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
