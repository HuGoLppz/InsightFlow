"""Endpoints de clientes nuevos y recurrentes (InsightFlow.md §7.4, D37) y de su retención (D77)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep, check_points
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.new_customers import (CustomerSpendOut, NewReturningEvolutionOut, NewReturningOut,
                                       NewReturningPoint, RetentionOut,
                                       SecondPurchaseOut)
from app.services import cohorts, customer_spend, new_customers, second_purchase
from app.services.indicators import Granularity

router = APIRouter(prefix="/companies/{company_id}/new-customers", tags=["clientes"])
cohorts_router = APIRouter(prefix="/companies/{company_id}/cohorts", tags=["clientes"])


@router.get("", response_model=NewReturningOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep):
    """Clientes nuevos y recurrentes del periodo, por moneda, con desde cuándo hay historia."""
    def build() -> NewReturningOut:
        result = new_customers.summary(session, access=access, date_from=date_from,
                                       date_to=date_to, place=place)
        return NewReturningOut(**asdict(result), definitions=new_customers.DEFINITIONS)
    return saved.respond(build)


@router.get("/evolution", response_model=NewReturningEvolutionOut)
def get_evolution(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                  session: SessionDep, place: PlaceDep, saved: SavedDep,
                  granularity: Granularity = Granularity.MONTH):
    """Clientes nuevos y recurrentes de una moneda por día, semana o mes."""
    check_points(date_from, date_to, granularity)

    def build() -> NewReturningEvolutionOut:
        points = new_customers.evolution(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            granularity=granularity, place=place)
        return NewReturningEvolutionOut(
            currency=currency, granularity=granularity.value,
            points=[NewReturningPoint.model_validate(p) for p in points])
    return saved.respond(build)


@cohorts_router.get("", response_model=RetentionOut)
def get_retention(currency: str, access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                  saved: SavedDep):
    """Qué parte de los clientes vuelve a comprar en los meses siguientes a su primera compra
    (D77). Mira toda la historia, no un periodo."""
    def build() -> RetentionOut:
        result = cohorts.retention(session, access=access, currency=currency, place=place)
        return RetentionOut(**asdict(result), definitions=cohorts.DEFINITIONS)
    return saved.respond(build)


@cohorts_router.get("/spend", response_model=CustomerSpendOut)
def get_spend(currency: str, access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
              saved: SavedDep):
    """Cuánto gasta de media un cliente en sus primeros 3, 6 y 12 meses (D85). Toda la historia."""
    def build() -> CustomerSpendOut:
        result = customer_spend.customer_spend(session, access=access, currency=currency,
                                               place=place)
        return CustomerSpendOut(**asdict(result), definitions=customer_spend.DEFINITIONS)
    return saved.respond(build)


@cohorts_router.get("/second-purchase", response_model=SecondPurchaseOut)
def get_second_purchase(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                        session: SessionDep, place: PlaceDep, saved: SavedDep):
    """De los clientes cuya primera compra cae en el periodo, cuántos vuelven, cuánto tardan y
    qué compran (D100)."""
    def build() -> SecondPurchaseOut:
        result = second_purchase.second_purchase(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            place=place)
        return SecondPurchaseOut(**asdict(result), definitions=second_purchase.DEFINITIONS)
    return saved.respond(build)
