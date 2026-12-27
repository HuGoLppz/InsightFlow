"""Clientes o productos que quizá estén repetidos (D118). Solo se sugieren: decide una persona.

- **Productos:** el mismo nombre salvo mayúsculas, tildes, espacios y signos, o casi igual: las
  mismas palabras en otro orden, o una sola palabra con una letra de diferencia. Un número o una
  talla distintos no son una errata: no se sugieren.
- **Clientes:** el mismo código salvo mayúsculas, espacios y ceros a la izquierda, o el mismo
  correo, que no se enseña.

Nunca se comparan todos con todos: se agrupan por una clave que los repetidos comparten. Con un
catálogo muy grande se miran los productos más vendidos, y cada búsqueda tiene un tiempo máximo;
si algo queda sin mirar, `complete` lo dice.
"""

from __future__ import annotations

import re
import time
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models import CodeKind, Company, DismissedMatch, MergedCode, SalesLine
from app.services import merges, search
from app.services.access import CompanyAccess, Permission
from app.services.analysis import more_work_memory
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.products import PRODUCT_TYPES
from app.services.sales import counted_sales_lines

MAX_ITEMS = 30
MAX_PRODUCTS = 20_000
MAX_GROUPS = 1_000          # Grupos de clientes parecidos que se miran.
MAX_IN_GROUP = 50
# Un correo en más clientes no identifica a nadie: será el de la tienda o uno de relleno.
MAX_SHARING_EMAIL = 5
SECONDS = 3.0               # De cada búsqueda.
MIN_LETTERS = 4             # Una palabra más corta puede ser una talla o una medida.
_CANCELED = "57014"


class Reason(StrEnum):
    """Por qué se parecen, de más a menos seguro."""
    SAME_NAME = "same_name"
    SAME_CODE = "same_code"
    SAME_EMAIL = "same_email"
    SIMILAR_NAME = "similar_name"


@dataclass(frozen=True, slots=True)
class Sales:
    currency: str
    net_sales: Decimal
    orders: int


@dataclass(frozen=True, slots=True)
class Candidate:
    code: str
    name: str | None
    sales: list[Sales]              # Por moneda: nunca se suman (D24).
    first_sale: date | None
    last_sale: date | None


@dataclass(frozen=True, slots=True)
class Match:
    reason: Reason
    main: Candidate                 # El que tiene más líneas de venta: se propone como principal.
    other: Candidate


@dataclass(frozen=True, slots=True)
class Matches:
    items: list[Match]
    more: bool                      # Hay más de las que se enseñan.
    complete: bool                  # Se ha podido mirar todo.


@dataclass(slots=True)
class _Found:
    """Los grupos de códigos parecidos y cuántas líneas tiene cada código."""
    groups: list[tuple[Reason, list[str]]]
    lines: dict[str, int]
    complete: bool = True


def suggestions(session: Session, *, access: CompanyAccess, kind: CodeKind) -> Matches:
    access.require(Permission.MERGE_CODES)
    more_work_memory(session)
    found = (_products if kind is CodeKind.PRODUCT else _customers)(session, access)
    pairs = _pairs(found, _dismissed(session, access, kind))
    chosen = pairs[:MAX_ITEMS]
    sides = _candidates(session, access, kind, sorted({c for _, *codes in chosen for c in codes}))
    return Matches([Match(reason, sides[main], sides[other]) for reason, main, other in chosen
                    # Una carga revertida mientras se buscaba.
                    if main in sides and other in sides],
                   more=len(pairs) > MAX_ITEMS, complete=found.complete)


def _pairs(found: _Found, dismissed: set[tuple[str, str]]) -> list[tuple[Reason, str, str]]:
    """De cada grupo, cada código con el de más ventas con el que no se haya descartado."""
    weight = lambda code: (-found.lines[code], code)       # noqa: E731
    pairs: dict[tuple[str, str], Reason] = {}
    order = list(Reason)
    for reason, codes in sorted(found.groups, key=lambda g: order.index(g[0])):
        members = sorted(set(codes), key=weight)[:MAX_IN_GROUP]
        for position, code in enumerate(members):
            main = next((m for m in members[:position] if _pair(m, code) not in dismissed), None)
            if main is not None and (code, main) not in pairs:
                pairs.setdefault((main, code), reason)
    return sorted(((reason, main, code) for (main, code), reason in pairs.items()),
                  key=lambda p: (order.index(p[0]), -found.lines[p[2]], p[1], p[2]))


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


def _dismissed(session: Session, access: CompanyAccess, kind: CodeKind) -> set[tuple[str, str]]:
    """Las parejas descartadas, con sus principales de ahora: lo descartado no vuelve porque uno
    de los dos se haya unido después a otro."""
    mains = dict(session.execute(select(MergedCode.code, MergedCode.main_code).where(
        MergedCode.company_id == access.company_id, MergedCode.kind == kind)).all())
    return {_pair(mains.get(a, a), mains.get(b, b)) for a, b in session.execute(
        select(DismissedMatch.code_a, DismissedMatch.code_b).where(
            DismissedMatch.company_id == access.company_id, DismissedMatch.kind == kind))}


# --- Productos -------------------------------------------------------------------

def _products(session: Session, access: CompanyAccess) -> _Found:
    named = (search.entries(access, "product").where(search.NAME != "")
             .with_only_columns(search.ORIGINAL.label("code"), search.MAIN.label("main"),
                                search.NAME.label("name"), func.sum(search.LINES).label("lines"),
                                func.max(search.LAST_AT).label("last"))
             .group_by(search.ORIGINAL, search.MAIN, search.NAME).subquery("named"))
    # El nombre de cada código, como en D35: el más frecuente y, en el empate, el más reciente.
    first = (select(named.c.code, named.c.main, named.c.name,
                    func.sum(named.c.lines).over(partition_by=named.c.code).label("total"),
                    func.row_number().over(partition_by=named.c.code, order_by=(
                        named.c.lines.desc(), named.c.last.desc(), named.c.name)).label("position"))
             .subquery("first"))
    rows = _in_time(session, select(first.c.main, first.c.name, first.c.total)
                    .where(first.c.position == 1)
                    .order_by(first.c.total.desc(), first.c.code).limit(MAX_PRODUCTS + 1))
    if rows is None:
        return _Found([], {}, complete=False)
    lines: dict[str, int] = defaultdict(int)
    for main, _, total in rows[:MAX_PRODUCTS]:
        lines[main] += int(total)
    groups, complete = similar_names(((main, name) for main, name, _ in rows[:MAX_PRODUCTS]),
                                     time.monotonic() + SECONDS)
    return _Found(groups, lines, complete and len(rows) <= MAX_PRODUCTS)


def similar_names(products: Iterable[tuple[str, str]],
                  deadline: float) -> tuple[list[tuple[Reason, list[str]]], bool]:
    """Los grupos de productos (código, nombre) que se parecen, y si dio tiempo a mirarlos todos.

    Coste proporcional al número de productos: cada uno se guarda bajo las claves que tendría en
    común con otro casi igual, y solo se juntan los que comparten alguna."""
    same: dict = defaultdict(set)
    any_order: dict = defaultdict(set)
    but_one: dict = defaultdict(set)        # Las demás palabras -> (código, la que falta).
    complete = True
    for number, (code, name) in enumerate(products):
        if number % 500 == 0 and time.monotonic() > deadline:
            complete = False
            break
        words = _words(name)
        if not words:
            continue
        same["".join(words)].add(code)
        any_order[tuple(sorted(words))].add(code)
        for i, word in enumerate(words):
            if len(word) >= MIN_LETTERS and word.isalpha():
                but_one[(i, *words[:i], None, *words[i + 1:])].add((code, word))

    groups = [(Reason.SAME_NAME, sorted(codes)) for codes in same.values() if len(codes) > 1]
    groups += [(Reason.SIMILAR_NAME, sorted(codes)) for codes in any_order.values() if len(codes) > 1]
    for candidates in but_one.values():
        if len(candidates) < 2:
            continue
        if time.monotonic() > deadline:
            complete = False
            break
        # Dos palabras con una letra cambiada, de más, de menos o bailada quedan iguales al
        # quitarles una.
        shortened: dict = defaultdict(set)
        for code, word in candidates:
            for variant in {word, *(word[:i] + word[i + 1:] for i in range(len(word)))}:
                shortened[variant].add(code)
        groups += [(Reason.SIMILAR_NAME, sorted(codes)) for codes in shortened.values() if len(codes) > 1]
    return groups, complete


def _words(name: str) -> list[str]:
    """Sin mayúsculas, tildes ni signos. La coma o el punto de un número se conservan: 1,5 no
    es 15."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.casefold())
                    if not unicodedata.combining(c))
    return re.findall(r"\d+(?:[.,]\d+)*|[^\W\d_]+", plain.replace(",", "."))


# --- Clientes --------------------------------------------------------------------

def _customers(session: Session, access: CompanyAccess) -> _Found:
    key = func.ltrim(func.lower(func.regexp_replace(search.ORIGINAL, r"\s+", "", "g")), "0")
    by_code = (search.entries(access, "customer")
               .with_only_columns(key.label("key"), search.MAIN.label("main"),
                                  func.sum(search.LINES).label("lines"))
               .group_by(key, search.MAIN).subquery("by_code"))
    email = func.lower(SalesLine.customer_email)
    by_email = (counted_sales_lines(access)
                .where(SalesLine.customer_email.is_not(None), SalesLine.customer_ref.is_not(None))
                .with_only_columns(email.label("key"), SalesLine.customer_ref.label("main"),
                                   func.count().label("lines"))
                .group_by(email, SalesLine.customer_ref).subquery("by_email"))
    found = _Found([], {})
    for reason, keyed, largest in ((Reason.SAME_CODE, by_code, MAX_IN_GROUP),
                                   (Reason.SAME_EMAIL, by_email, MAX_SHARING_EMAIL)):
        rows = _in_time(session, select(func.array_agg(keyed.c.main), func.array_agg(keyed.c.lines))
                        .group_by(keyed.c.key).having(func.count().between(2, largest))
                        .order_by(func.sum(keyed.c.lines).desc(), func.min(keyed.c.main))
                        .limit(MAX_GROUPS + 1))
        if rows is None or len(rows) > MAX_GROUPS:
            found.complete = False
        for mains, lines in (rows or [])[:MAX_GROUPS]:
            found.groups.append((reason, list(mains)))
            for main, count in zip(mains, lines):
                found.lines[main] = max(found.lines.get(main, 0), int(count))
    return found


# --- Lo común --------------------------------------------------------------------

def _in_time(session: Session, query: Select) -> list | None:
    """Las filas de la consulta, o None si tarda más de SECONDS."""
    before = session.scalar(select(func.current_setting("statement_timeout")))
    try:
        with session.begin_nested():
            session.execute(select(func.set_config("statement_timeout", f"{SECONDS * 1000:.0f}", True)))
            rows = list(session.execute(query).all())
            session.execute(select(func.set_config("statement_timeout", before, True)))
            return rows
    except OperationalError as exc:
        if getattr(exc.orig, "sqlstate", None) != _CANCELED:
            raise
        return None


def _candidates(session: Session, access: CompanyAccess, kind: CodeKind,
                codes: list[str]) -> dict[str, Candidate]:
    """Ventas, pedidos y fechas de cada código, de toda su historia. Los importes, como en su
    ficha: los de un producto van sin descuentos (D34)."""
    if not codes:
        return {}
    is_product = kind is CodeKind.PRODUCT
    ref = SalesLine.product_ref if is_product else SalesLine.customer_ref
    is_sale = SalesLine.line_type == LineType.SALE
    zone = ZoneInfo(session.get(Company, access.company_id).timezone)
    day = cast(func.timezone(zone.key, SalesLine.transaction_date), Date)
    sales: dict[str, list] = defaultdict(list)
    for code, *figures in session.execute(
            counted_sales_lines(access)
            .where(merges.is_one_of(session, access, kind, codes),
                   SalesLine.line_type.in_(PRODUCT_TYPES if is_product else NET_SALES_TYPES))
            .with_only_columns(ref, SalesLine.currency, func.sum(SalesLine.amount),
                               func.count(SalesLine.document_id.distinct()).filter(is_sale),
                               func.min(day).filter(is_sale), func.max(day).filter(is_sale))
            .group_by(ref, SalesLine.currency).order_by(ref, SalesLine.currency)):
        sales[code].append(figures)
    names = search.product_names(session, access, codes) if is_product else {}
    return {code: Candidate(
        code, names.get(code), [Sales(currency, net, orders) for currency, net, orders, *_ in rows],
        min((first for *_, first, _ in rows if first), default=None),
        max((last for *_, last in rows if last), default=None)) for code, rows in sales.items()}
