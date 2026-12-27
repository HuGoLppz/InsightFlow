"""Clientes y productos repetidos (D118): decir que un código cuenta como otro, y deshacerlo.

Las líneas importadas no se tocan. La equivalencia está en `merged_codes` y se aplica al leer,
en un solo sitio: SalesLine (models/merges.py) y, para el buscador, search.entries. Por eso una
unión se ve al momento en todos los análisis, vale para lo que se importe después y deshacerla
deja las cifras como estaban. Los totales precalculados no llevan clientes ni productos, así que
no hay nada que recalcular; los resultados guardados se descartan (saved_results).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Text, cast, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import CodeKind, DismissedMatch, MergedCode, SalesLine, User
from app.services import activity, saved_results, search
from app.services.access import CompanyAccess, Permission
from app.services.activity import Action
from app.services.errors import Conflict, NotFound
from app.services.pagination import Direction, Page, sorted_page

MAX_PER_KIND = 10_000

# Sin el código: el de un cliente puede ser un dato personal, y un error acaba en los registros.
_UNKNOWN = texts({CodeKind.CUSTOMER: "no hay ninguna venta confirmada de uno de los dos clientes",
            CodeKind.PRODUCT: "no hay ninguna venta confirmada de uno de los dos productos"})
_MERGED = texts({CodeKind.CUSTOMER: "ese cliente ya está unido a otro: sepáralo antes",
           CodeKind.PRODUCT: "ese producto ya está unido a otro: sepáralo antes"})
_SAME = texts({CodeKind.CUSTOMER: "ya son el mismo cliente", CodeKind.PRODUCT: "ya son el mismo producto"})


@dataclass(frozen=True, slots=True)
class Merge:
    id: uuid.UUID
    kind: CodeKind
    code: str
    name: str | None            # Solo en los productos, el del código original.
    main_code: str
    main_name: str | None
    created_at: datetime
    user_name: str | None       # None si la cuenta se ha borrado.


@dataclass(frozen=True, slots=True)
class GroupCode:
    code: str
    name: str | None


@dataclass(frozen=True, slots=True)
class Group:
    main_code: str
    codes: list[GroupCode]      # Los unidos a él, sin él mismo.


def main_code(session: Session, access: CompanyAccess, kind: CodeKind, code: str) -> str:
    """El código con el que cuentan las ventas de `code`: el principal si está unido, o él mismo."""
    access.require(Permission.VIEW)
    return session.scalar(select(MergedCode.main_code).where(
        MergedCode.company_id == access.company_id, MergedCode.kind == kind,
        MergedCode.code == code)) or code


def all_mains(session: Session, access: CompanyAccess, kind: CodeKind) -> dict[str, str]:
    """El principal de cada código unido, para lo que no sale de SalesLine (las existencias)."""
    return dict(session.execute(_rows(access, kind).with_only_columns(
        MergedCode.code, MergedCode.main_code)).all())


def is_one_of(session: Session, access: CompanyAccess, kind: CodeKind, mains: list[str]):
    """Condición para quedarse con las líneas de unos clientes o productos, por su principal.

    Bastaría con comparar el principal, pero PostgreSQL tendría que unir antes todas las líneas.
    Diciéndole además qué códigos reúnen, descarta las demás al leerlas."""
    column, original = ((SalesLine.customer_ref, SalesLine.original_customer_ref)
                        if kind is CodeKind.CUSTOMER else
                        (SalesLine.product_ref, SalesLine.original_product_ref))
    joined = session.scalars(_rows(access, kind).where(MergedCode.main_code.in_(mains))
                             .with_only_columns(MergedCode.code))
    return column.in_(mains) & original.in_([*mains, *joined])


def group(session: Session, *, access: CompanyAccess, kind: CodeKind, code: str) -> Group:
    """Qué códigos reúne el cliente o producto de `code`, para su ficha."""
    main = main_code(session, access, kind, code)
    codes = list(session.scalars(_rows(access, kind).where(MergedCode.main_code == main)
                                 .with_only_columns(MergedCode.code)))
    codes.sort(key=lambda c: (c.lower(), c))
    names = _names(session, access, kind, codes)
    return Group(main, [GroupCode(c, names.get(c)) for c in codes])


def list_merges(session: Session, *, access: CompanyAccess, kind: CodeKind, limit: int = 20,
                after: str | None = None) -> Page[Merge]:
    """Lo unido, lo último primero, por páginas."""
    access.require(Permission.MERGE_CODES)
    query = (_rows(access, kind).add_columns(User.display_name)
             .outerjoin(User, User.id == MergedCode.created_by))
    order = cast(MergedCode.id, Text)       # UUID v7: por fecha de creación.
    rows, cursor = sorted_page(session, query, value=order, key=order, type_="text",
                               direction=Direction.DESC, limit=limit, after=after,
                               kind=f"merges:{kind.value}")
    names = _names(session, access, kind,
                   sorted({c for row in rows for c in (row.MergedCode.code, row.MergedCode.main_code)}))
    return Page([_merge(row.MergedCode, row.display_name, names) for row in rows], cursor)


def merge(session: Session, *, access: CompanyAccess, kind: CodeKind, code: str,
          main: str) -> Merge:
    """`code` pasa a contar como `main`, con todo lo que ya estuviera unido a él.

    Si `main` está unido a otro, el principal es ese otro: nunca quedan cadenas."""
    access.require(Permission.MERGE_CODES)
    _lock(session, access)
    target = main_code(session, access, kind, main)
    if main_code(session, access, kind, code) == target:
        raise Conflict(_SAME[kind])
    if session.scalar(_rows(access, kind).where(MergedCode.code == code)) is not None:
        raise Conflict(_MERGED[kind])
    _require_sales(session, access, kind, code, main)
    if session.scalar(select(func.count()).select_from(_rows(access, kind).subquery())) >= MAX_PER_KIND:
        raise Conflict(_("La empresa ya tiene {max} códigos unidos: separa alguno para unir otro.",
                       max=MAX_PER_KIND))
    for row in session.scalars(_rows(access, kind).where(MergedCode.main_code == code)):
        row.main_code = target
    created = MergedCode(company_id=access.company_id, kind=kind, code=code, main_code=target,
                         joined_to=target, created_by=access.user_id)
    session.add(created)
    _changed(session, access, Action.CODES_MERGED, created)
    session.flush()
    user_name = session.scalar(select(User.display_name).where(User.id == access.user_id))
    result = _merge(created, user_name, _names(session, access, kind, [code, target]))
    session.commit()
    return result


def undo(session: Session, *, access: CompanyAccess, merge_id: uuid.UUID) -> None:
    """Separa un código, y con él los que se le habían unido antes: todo queda como si esta
    unión no se hubiera hecho."""
    access.require(Permission.MERGE_CODES)
    _lock(session, access)
    undone = session.scalar(select(MergedCode).where(MergedCode.company_id == access.company_id,
                                                     MergedCode.id == merge_id))
    if undone is None:
        raise NotFound(_("no existe esa unión en esta empresa"))
    joined: dict[str, list[MergedCode]] = {}
    for row in session.scalars(_rows(access, undone.kind)
                               .where(MergedCode.main_code == undone.main_code)):
        joined.setdefault(row.joined_to, []).append(row)
    pending = [undone.code]
    while pending:
        for row in joined.get(pending.pop(), []):
            pending.append(row.code)
            row.main_code = undone.code
    session.delete(undone)
    _changed(session, access, Action.CODES_SEPARATED, undone)
    session.commit()


def dismiss(session: Session, *, access: CompanyAccess, kind: CodeKind, code: str,
            other: str) -> None:
    """Dos códigos parecidos que no son lo mismo: no se vuelven a sugerir."""
    access.require(Permission.MERGE_CODES)
    if code == other:
        raise ValueError(_("elige dos códigos distintos"))
    _require_sales(session, access, kind, code, other)
    first, second = sorted((code, other))
    session.execute(insert(DismissedMatch).values(
        company_id=access.company_id, kind=kind, code_a=first, code_b=second)
        .on_conflict_do_nothing())
    session.commit()


def _rows(access: CompanyAccess, kind: CodeKind):
    return select(MergedCode).where(MergedCode.company_id == access.company_id,
                                    MergedCode.kind == kind)


def _require_sales(session: Session, access: CompanyAccess, kind: CodeKind, *codes: str) -> None:
    found = set(session.scalars(search.entries(access, kind.value).with_only_columns(search.ORIGINAL)
                                .where(search.ORIGINAL.in_(codes)).distinct()))
    if found != set(codes):
        raise NotFound(_UNKNOWN[kind])


def _lock(session: Session, access: CompanyAccess) -> None:
    """Dos uniones a la vez podrían dejar una cadena entre las dos."""
    session.execute(select(func.pg_advisory_xact_lock(
        func.hashtextextended(f"merged_codes:{access.company_id}", 0))))


def _changed(session: Session, access: CompanyAccess, action: Action, row: MergedCode) -> None:
    # El código de un cliente no se apunta: puede ser un dato personal.
    target = f"{row.code} → {row.main_code}" if row.kind is CodeKind.PRODUCT else ""
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action,
                    target=target, detail=row.kind.value)
    session.flush()
    saved_results.forget(session, access.company_id)
    # Sin estadísticas al día, PostgreSQL elige planes mucho más lentos (ver la migración).
    session.execute(text("ANALYZE merged_codes"))


def _names(session: Session, access: CompanyAccess, kind: CodeKind,
           codes: list[str]) -> dict[str, str]:
    if kind is CodeKind.CUSTOMER or not codes:
        return {}
    return search.product_names(session, access, codes, by=search.ORIGINAL)


def _merge(row: MergedCode, user_name: str | None, names: dict[str, str]) -> Merge:
    return Merge(row.id, row.kind, row.code, names.get(row.code), row.main_code,
                 names.get(row.main_code), row.created_at, user_name)
