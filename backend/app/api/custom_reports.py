"""Informes a medida (D99): la lista cerrada de lo que se puede pedir, el informe y su archivo.

Guardarlos, compartirlos y borrarlos va por las vistas guardadas (D103), con la pantalla
«report».
"""

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response

from app.i18n import N_, _
from app.api.analysis import CompareDep, PlaceDep, SavedDep, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import Company
from app.schemas.custom_reports import ReportCatalogOut, ReportOut
from app.services import custom_reports, report_files
from app.services.access import Permission
from app.services.export import MEDIA_TYPES, ExportFormat

router = APIRouter(prefix="/companies/{company_id}/reports", tags=["informes a medida"])

_FILES = {200: {"description": "El archivo", "content": {
    media.split(";")[0]: {"schema": {"type": "string", "format": "binary"}}
    for media in MEDIA_TYPES.values()}}}


def get_definition(group: Annotated[list[str], Query()], figure: Annotated[list[str], Query()],
                   sort: str | None = None, direction: str | None = None,
                   rows: int | None = None) -> custom_reports.Definition:
    return or_422(lambda: custom_reports.Definition(tuple(group), tuple(figure), sort, direction,
                                                    rows))


DefinitionDep = Annotated[custom_reports.Definition, Depends(get_definition)]


@router.get("/catalog", response_model=ReportCatalogOut)
def get_catalog(access: CompanyAccessDep, session: SessionDep):
    """Por qué se puede agrupar, qué cifras hay y los informes ya hechos. Sin costes en las
    ventas, no se ofrecen el margen ni el coste."""
    costs = custom_reports.has_costs(session, access)
    figures = {key: f for key, f in custom_reports.FIGURES.items() if costs or not f.needs_costs}
    return ReportCatalogOut(
        groups=[{"id": key, "label": _(label)}
                for key, (label, _missing) in custom_reports.GROUPS.items()],
        time_groups=["day", "week", "month", "quarter", "year"],
        figures=[{"id": key, "label": _(f.label), "kind": f.kind, "definition": _(f.definition),
                  "without": list(f.without), "why": _(f.why) if f.why else ""}
                 for key, f in figures.items()],
        templates=[{"id": t.id, "name": _(t.name), "description": _(t.description),
                    "groups": list(t.groups), "figures": [f for f in t.figures if f in figures],
                    "sort": t.sort, "direction": t.direction, "period": t.period, "rows": t.rows}
                   for t in custom_reports.TEMPLATES],
        max_figures=custom_reports.MAX_FIGURES, max_rows=custom_reports.MAX_ROWS)


@router.get("/run", response_model=ReportOut)
def run_report(access: CompanyAccessDep, session: SessionDep, saved: SavedDep,
               definition: DefinitionDep, place: PlaceDep, compare: CompareDep, date_from: date,
               date_to: date,
               offset: Annotated[int, Query(ge=0)] = 0,
               page_size: Annotated[int, Query(ge=1, le=1000)] = custom_reports.PAGE_SIZE):
    """El informe, por páginas de filas en cada moneda (50, o hasta 1000 para imprimirlo)."""
    def build() -> ReportOut:
        report = custom_reports.run(session, access=access, definition=definition,
                                    date_from=date_from, date_to=date_to, place=place,
                                    offset=offset, page_size=page_size, compare=compare)
        return report_files.to_schema(report, page_size)
    return saved.respond(build)


DEFAULT_NAME = N_("Informe")


@router.get("/export", response_class=Response, responses=_FILES)
def export_report(access: CompanyAccessDep, session: SessionDep, definition: DefinitionDep,
                  place: PlaceDep, compare: CompareDep, date_from: date, date_to: date,
                  format: ExportFormat = ExportFormat.CSV,
                  name: Annotated[str, Query(max_length=60)] = DEFAULT_NAME):
    """Todas las filas del informe, con su total, en CSV o Excel (D72)."""
    access.require(Permission.EXPORT)
    if name == DEFAULT_NAME:             # El de por defecto, en el idioma de quien lo pide.
        name = _(name)
    report = or_422(lambda: custom_reports.run(
        session, access=access, definition=definition, date_from=date_from, date_to=date_to,
        place=place, page_size=None, compare=compare))
    company = session.get(Company, access.company_id)
    content = report_files.content(report, format, company=company.name, timezone=company.timezone,
                                   name=name, place=place,
                                   now=datetime.now(ZoneInfo(company.timezone)))
    filename = report_files.filename(report, format, company=company.name, name=name)
    return Response(content, media_type=MEDIA_TYPES[format], headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})
