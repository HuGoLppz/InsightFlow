"""Comparación con otras tiendas (D115)."""

from fastapi import APIRouter

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.benchmark import BenchmarkIn, BenchmarkOut
from app.services import benchmark

router = APIRouter(prefix="/companies/{company_id}/benchmark", tags=["comparación"])


@router.get("", response_model=BenchmarkOut)
def get_benchmark(access: CompanyAccessDep, session: SessionDep):
    """Las cifras propias del último mes calculado frente a las del sector. Sin participar, o
    sin 10 empresas en el grupo, no hay cifras del grupo."""
    return benchmark.overview(session, access=access)


@router.put("", response_model=BenchmarkOut)
def put_benchmark(data: BenchmarkIn, access: CompanyAccessDep, session: SessionDep):
    """Entra en la comparación con un sector o sale (`sector` vacío). Solo el propietario."""
    or_422(lambda: benchmark.set_sector(session, access=access, sector=data.sector))
    return benchmark.overview(session, access=access)
