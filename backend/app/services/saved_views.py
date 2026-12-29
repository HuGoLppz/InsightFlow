"""Vistas guardadas (D103): guardar con un nombre una pantalla con sus filtros. Los informes a
medida (D99) son una de ellas, con sus columnas, y siguen las mismas reglas.

No se guarda nunca una dirección: solo una pantalla de la lista (ViewScreen) y los filtros
que esa pantalla conoce, con valores de la forma esperada. Así nadie puede compartir un
enlace hacia fuera. Cada persona ve las suyas y las compartidas de la empresa.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import CompanyMembership, SavedView, User, ViewScreen
from app.services import activity, custom_reports, scheduled_downloads
from app.services.activity import Action
from app.services.access import AccessDenied, CompanyAccess, Permission
from app.services.errors import Conflict, NotFound

MAX_PER_PERSON = 50
MAX_NAME = 60
MAX_VALUE = 200
NOT_FOUND = N_("no existe esa vista en esta empresa")

_DAY = r"\d{4}-\d{2}-\d{2}"
_ORDER = r"[a-z_]+(\.(asc|desc))?"
# La forma de cada filtro, como va en la dirección de la página.
_FORMS = {
    # D27 y D86: un periodo relativo se guarda por su nombre y sigue siéndolo al abrirlo.
    "periodo": r"last30|last3m|last12m|all|thisMonth|lastMonth|thisYear",
    "desde": _DAY, "hasta": _DAY,
    # D130: «nada» es no comparar, y «auto», lo que la página elige sin que nadie diga nada.
    "comparar": r"anterior|anual|fechas|nada|auto", "comparar_desde": _DAY, "comparar_hasta": _DAY,
    "pais": None, "region": None, "tienda": None, "canal": None, "vendedor": None,
    "proveedor": None, "marca": None, "pago": None,
    "producto": None, "modelo": None, "categoria": None, "nombre": None,
    # D134: la tienda, el país o la región elegida en su lista.
    "elegido": None,
    "grupo": r"\d",
    "moneda": r"[A-Z]{3}",
    "ver": r"[a-z_]+",
    "agrupar": r"[a-z_]+(,[a-z_]+)?", "columnas": r"[a-z_]+(,[a-z_]+)*", "filas": r"\d{1,5}",
    "orden": _ORDER, "orden_categorias": _ORDER, "orden_promociones": _ORDER,
}
_COMMON = {"periodo", "desde", "hasta", "pais", "region", "tienda", "canal", "vendedor",
           "proveedor", "marca", "pago"}
_COMPARE = {"comparar", "comparar_desde", "comparar_hasta"}        # D74 y D86 en el panel; D120 en las listas y los informes.
SCREEN_PARAMS: dict[ViewScreen, frozenset[str]] = {
    screen: frozenset(_COMMON | extra) for screen, extra in {
        ViewScreen.PANEL: _COMPARE,
        ViewScreen.PRODUCTS: {"ver", "orden", "producto", "modelo", "categoria", "nombre", "moneda"} | _COMPARE,
        ViewScreen.COUNTRIES: {"ver", "orden", "elegido", "nombre", "moneda"} | _COMPARE,
        ViewScreen.ORIGINS: {"ver", "orden", "elegido", "nombre", "moneda"} | _COMPARE,
        ViewScreen.RETURNS: {"ver", "orden", "orden_categorias", "orden_promociones"},
        ViewScreen.CUSTOMERS: {"ver", "grupo", "orden"} | _COMPARE,
        ViewScreen.SCHEDULE: set(),
        ViewScreen.REPORT: {"agrupar", "columnas", "orden", "filas"} | _COMPARE,
    }.items()}


@dataclass(frozen=True, slots=True)
class View:
    id: uuid.UUID
    name: str
    screen: ViewScreen
    params: dict[str, str]
    shared: bool
    mine: bool
    owner_name: str
    can_delete: bool


def check_params(screen: ViewScreen, params: dict[str, str]) -> dict[str, str]:
    for key, value in params.items():
        if key not in SCREEN_PARAMS[screen]:
            raise ValueError(_("esta pantalla no admite uno de los filtros que se quieren guardar"))
        form = _FORMS[key]
        if not value or len(value) > MAX_VALUE or (form and not re.fullmatch(form, value)):
            raise ValueError(_("uno de los filtros que se quieren guardar no es válido"))
        if form == _DAY:
            date.fromisoformat(value)
    if screen is ViewScreen.REPORT:
        report_definition(params)
    return dict(params)


def report_definition(params: dict[str, str]) -> custom_reports.Definition:
    """El informe que dicen los filtros guardados, con las mismas reglas que al calcularlo."""
    sort, _, direction = params.get("orden", "").partition(".")
    return custom_reports.Definition(
        tuple(filter(None, params.get("agrupar", "").split(","))),
        tuple(filter(None, params.get("columnas", "").split(","))),
        sort or None, direction or None, int(params["filas"]) if "filas" in params else None)


def list_views(session: Session, *, access: CompanyAccess) -> list[View]:
    """Las propias y las compartidas, por nombre."""
    access.require(Permission.VIEW)
    rows = session.execute(
        _query(access).where(or_(SavedView.user_id == access.user_id, SavedView.shared))
        .order_by(func.lower(SavedView.name), SavedView.id))
    return [_view(access, *row) for row in rows]


def create(session: Session, *, access: CompanyAccess, name: str, screen: ViewScreen,
           params: dict[str, str], shared: bool) -> View:
    _require_write(access)
    params = check_params(screen, params)
    # Con la pertenencia bloqueada, dos peticiones a la vez no pasan del límite.
    session.execute(select(CompanyMembership.user_id).where(
        CompanyMembership.company_id == access.company_id,
        CompanyMembership.user_id == access.user_id).with_for_update())
    is_report = screen is ViewScreen.REPORT       # Los informes llevan su propia cuenta.
    saved = session.scalar(select(func.count()).select_from(SavedView).where(
        SavedView.company_id == access.company_id, SavedView.user_id == access.user_id,
        (SavedView.screen == ViewScreen.REPORT) == is_report))
    if saved >= MAX_PER_PERSON:
        raise Conflict(_("Ya tienes {max} informes guardados: borra alguno para guardar otro."
                         if is_report else
                         "Ya tienes {max} vistas guardadas: borra alguno para guardar otro.",
                         max=MAX_PER_PERSON))
    view = SavedView(company_id=access.company_id, user_id=access.user_id, name=name,
                     screen=screen, params=params, shared=shared)
    session.add(view)
    session.flush()
    if shared:
        _record(session, access, Action.VIEW_SHARED, view)
    created = _get(session, access, view.id)
    session.commit()
    return created


def update(session: Session, *, access: CompanyAccess, view_id: uuid.UUID,
           name: str | None = None, shared: bool | None = None,
           params: dict[str, str] | None = None) -> View:
    """Cambia el nombre, los filtros o si se comparte. Solo quien la guardó."""
    _require_write(access)
    view = _row(session, access, view_id)
    if view.user_id != access.user_id:
        raise AccessDenied(_("solo quien guardó la vista puede cambiarla"))
    before = (view.name, view.shared, view.params)
    if params is not None:
        view.params = check_params(view.screen, params)
    if name is not None:
        view.name = name
    if shared is not None:
        view.shared = shared
        if not shared:
            scheduled_downloads.drop_others(session, view)
    # Solo lo que ve el resto de la empresa: una vista propia sin compartir no se apunta.
    if (view.name, view.shared, view.params) != before and (before[1] or view.shared):
        action = (Action.VIEW_CHANGED if before[1] == view.shared
                  else Action.VIEW_SHARED if view.shared else Action.VIEW_UNSHARED)
        _record(session, access, action, view)
    session.flush()
    changed = _get(session, access, view_id)
    session.commit()
    return changed


def delete(session: Session, *, access: CompanyAccess, view_id: uuid.UUID) -> None:
    """La borra quien la guardó; si está compartida, también el propietario y los
    administradores."""
    _require_write(access)
    view = _row(session, access, view_id)
    if view.user_id != access.user_id and not _moderates(access):
        raise AccessDenied(_("solo quien guardó la vista, el propietario o un administrador pueden borrarla"))
    session.delete(view)
    if view.shared:
        _record(session, access, Action.VIEW_DELETED, view)
    session.commit()


def _record(session: Session, access: CompanyAccess, action: Action, view: SavedView) -> None:
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action,
                    target=view.name,
                    detail="report" if view.screen is ViewScreen.REPORT else "")


def _require_write(access: CompanyAccess) -> None:
    access.require(Permission.VIEW)
    access.require_trial(_("el periodo de prueba de esta empresa ha terminado: ya no permite guardar "
                           "ni cambiar vistas"))


def _moderates(access: CompanyAccess) -> bool:
    return Permission.MANAGE_COMPANY in access.permissions


def _row(session: Session, access: CompanyAccess, view_id: uuid.UUID) -> SavedView:
    """Una vista propia o compartida; la privada de otra persona, para los demás no existe."""
    view = session.scalar(select(SavedView).where(
        SavedView.company_id == access.company_id, SavedView.id == view_id,
        or_(SavedView.user_id == access.user_id, SavedView.shared)))
    if view is None:
        raise NotFound(_(NOT_FOUND))
    return view


def _query(access: CompanyAccess):
    return (select(SavedView, User.display_name).join(User, User.id == SavedView.user_id)
            .where(SavedView.company_id == access.company_id))


def _get(session: Session, access: CompanyAccess, view_id: uuid.UUID) -> View:
    return _view(access, *session.execute(_query(access).where(SavedView.id == view_id)).one())


def _view(access: CompanyAccess, view: SavedView, owner_name: str) -> View:
    mine = view.user_id == access.user_id
    return View(view.id, view.name, view.screen, view.params, view.shared, mine, owner_name,
                mine or (view.shared and _moderates(access)))
