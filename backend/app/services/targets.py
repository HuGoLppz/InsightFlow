"""Objetivos de ventas netas por mes y moneda, de toda la empresa (mejora 5, D89) y de cada
tienda y vendedor (D122). Son independientes: ninguno se calcula con los otros.

El «mes en curso» es el del último día con ventas, no el de hoy: los datos llegan por
archivos. No hay previsión: `pace` dice lo que tocaría llevar a estas alturas del mes según el año
anterior (D127). Las ventas de un mes son las mismas que enseña el panel
(D1 y D24), sin filtro de lugar.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import BatchStatus, Company, ImportBatch, SalesBucket, SalesTarget, TargetScope
from app.services import activity, indicators, origins
from app.services.activity import Action
from app.services.access import CompanyAccess, Permission
from app.services.company_calendar import company_year, months_of_year, year_label
from app.services.indicators import Granularity
from app.services.places import Dimension, group_key, group_text

_PLACES = {TargetScope.STORE: Dimension.STORE, TargetScope.SELLER: Dimension.SELLER}


@dataclass(frozen=True, slots=True)
class MonthTarget:
    month: int
    currency: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class TargetPlace:
    scope: TargetScope
    key: str
    name: str
    has_targets: bool               # Alguno, de cualquier año.


@dataclass(frozen=True, slots=True)
class Totals:
    """Lo que suman los objetivos del año en una moneda; None sin ninguno."""
    currency: str
    company: Decimal | None
    stores: Decimal | None
    sellers: Decimal | None


@dataclass(frozen=True, slots=True)
class YearTargets:
    year: int
    currencies: list[str]           # Las de las ventas y las de los objetivos.
    targets: list[MonthTarget]
    places: list[TargetPlace]
    totals: list[Totals]


@dataclass(frozen=True, slots=True)
class Progress:
    currency: str
    target: Decimal
    net_sales: Decimal
    percent: Decimal                # Con un decimal.
    remaining: Decimal              # 0 si ya se ha llegado.
    excess: Decimal                 # Lo que lo pasa; 0 si no.


class PaceMethod(StrEnum):
    LAST_YEAR = "last_year"
    DAYS = "days"


@dataclass(frozen=True, slots=True)
class Pace:
    """Lo que tocaría llevar del objetivo el último día con ventas (D127)."""
    expected: Decimal
    difference: Decimal             # Ventas menos lo que tocaría.
    share_pct: Decimal
    method: PaceMethod


@dataclass(frozen=True, slots=True)
class CompanyProgress(Progress):
    pace: Pace | None               # None si el mes no ha empezado.


@dataclass(frozen=True, slots=True)
class PlaceProgress(Progress):
    scope: TargetScope
    key: str
    name: str


@dataclass(frozen=True, slots=True)
class MonthProgress:
    month: date | None              # Su primer día; None sin ventas.
    last_day: date | None           # Último día con ventas de la empresa.
    items: list[CompanyProgress]    # De la empresa: solo las monedas con objetivo ese mes.
    places: list[PlaceProgress]     # Tiendas y vendedores, primero el que va más lejos de llegar.


def month_end(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def of_year(session: Session, *, access: CompanyAccess, year: int | None = None,
            scope: TargetScope = TargetScope.COMPANY, key: str | None = None) -> YearTargets:
    """Un año es el de la empresa (D114). Sin `year`, el del último día con ventas; sin
    ventas, el de hoy. Los objetivos son los de `scope` y `key`, en el orden de sus meses."""
    access.require(Permission.VIEW)
    place = _place_text(scope, key)
    start = _year_start(session, access)
    if year is None:
        last_day = indicators.coverage(session, access=access).last_day or date.today()
        year = company_year(last_day, start)
    months = months_of_year(year, start)
    rows = session.scalars(select(SalesTarget).where(
        SalesTarget.company_id == access.company_id,
        SalesTarget.month >= months[0], SalesTarget.month <= months[-1])
        .order_by(SalesTarget.month, SalesTarget.currency)).all()
    sold = session.scalars(
        select(SalesBucket.currency).distinct()
        .join(ImportBatch, (ImportBatch.id == SalesBucket.import_batch_id)
              & (ImportBatch.company_id == SalesBucket.company_id))
        .where(SalesBucket.company_id == access.company_id,
               ImportBatch.status == BatchStatus.CONFIRMED)).all()
    currencies = sorted(set(sold) | {row.currency for row in rows})
    sums: dict[tuple[str, TargetScope], Decimal] = {}
    for row in rows:
        found = (row.currency, row.scope)
        sums[found] = sums.get(found, Decimal("0")) + row.amount
    return YearTargets(
        year, currencies,
        [MonthTarget(row.month.month, row.currency, row.amount) for row in rows
         if (row.scope, row.place_key) == (scope, place)],
        _places(session, access),
        [Totals(currency, *(sums.get((currency, kind)) for kind in TargetScope))
         for currency in sorted({row.currency for row in rows})])


def save_year(session: Session, *, access: CompanyAccess, year: int, currency: str,
              amounts: Sequence[Decimal | None], scope: TargetScope = TargetScope.COMPANY,
              key: str | None = None) -> None:
    """Deja los doce meses de ese año de la empresa y esa moneda como se dan, desde el primero
    de su año: sin importe, sin objetivo. De la empresa o, con `scope` y `key`, de una tienda o
    un vendedor."""
    access.require(Permission.MANAGE_COMPANY)
    place = _place_text(scope, key)
    name = None
    if scope is not TargetScope.COMPANY:
        name = next((p.name for p in _places(session, access) if (p.scope, p.key) == (scope, key)),
                    None)
        if name is None:
            raise ValueError(_("no hay ninguna tienda ni vendedor así en las ventas de la empresa"))
    start = _year_start(session, access)
    for month, amount in zip(months_of_year(year, start), amounts, strict=True):
        if amount is None:
            session.execute(delete(SalesTarget).where(
                SalesTarget.company_id == access.company_id, SalesTarget.scope == scope,
                SalesTarget.place_key == place, SalesTarget.month == month,
                SalesTarget.currency == currency))
        else:
            session.execute(
                insert(SalesTarget).values(company_id=access.company_id, scope=scope, place_key=place,
                                           month=month, currency=currency, amount=amount)
                .on_conflict_do_update(
                    index_elements=[SalesTarget.company_id, SalesTarget.scope, SalesTarget.place_key,
                                    SalesTarget.month, SalesTarget.currency],
                    set_={"amount": amount}))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.TARGETS_UPDATED, target=name or "", detail=f"{year_label(year, start)} {currency}")
    session.commit()


def progress(session: Session, *, access: CompanyAccess, month: date | None = None) -> MonthProgress:
    """Cuánto se lleva del objetivo de un mes; sin `month`, del mes en curso."""
    access.require(Permission.VIEW)
    last_day = indicators.coverage(session, access=access).last_day
    month = month or last_day
    if month is None:
        return MonthProgress(None, last_day, [], [])
    month = month.replace(day=1)
    targets = session.scalars(select(SalesTarget).where(
        SalesTarget.company_id == access.company_id, SalesTarget.month == month)
        .order_by(SalesTarget.currency)).all()
    if not targets:
        return MonthProgress(month, last_day, [], [])
    own = [row for row in targets if row.scope is TargetScope.COMPANY]
    sales = {block.currency: block.net_sales.value for block in indicators.summary(
        session, access=access, date_from=month, date_to=month_end(month)).current.by_currency} if own else {}
    shares = _last_year_shares(session, access, month, last_day) if own else {}
    items = []
    for row in own:
        done = _progress(row.currency, row.amount, sales.get(row.currency, Decimal("0")))
        items.append(CompanyProgress(
            done.currency, done.target, done.net_sales, done.percent, done.remaining, done.excess,
            _pace(done, month, last_day, shares.get(row.currency))))
    return MonthProgress(month, last_day, items, _places_progress(session, access, month, targets))


def _last_year_shares(session: Session, access: CompanyAccess, month: date,
                      last_day: date | None) -> dict[str, Decimal]:
    """Qué parte de ese mes se había vendido el año anterior hasta el mismo día, por moneda. Vacío
    si los datos no lo cubren entero o si no saldría una parte (entre 0 y 1)."""
    first_day = indicators.coverage(session, access=access).first_day
    if last_day is None or last_day < month or month.year <= indicators.FIRST_DAY.year:
        return {}
    before = indicators.year_before(month)
    if first_day > before:
        return {}
    days = (last_day - month).days + 1
    shares = {}
    for series in indicators.evolution(session, access=access, date_from=before,
                                       date_to=month_end(before), granularity=Granularity.DAY):
        amounts = [amount for _, amount in series.points]
        total, sold = sum(amounts, Decimal("0")), sum(amounts[:days], Decimal("0"))
        if total > 0 and 0 <= sold <= total:
            shares[series.currency] = sold / total
    return shares


def _pace(done: Progress, month: date, last_day: date | None,
          last_year: Decimal | None) -> Pace | None:
    if last_day is None or last_day < month:
        return None
    end = month_end(month)
    if last_day >= end:             # Acabado: tocaba todo.
        share, method = Decimal("1"), PaceMethod.DAYS if last_year is None else PaceMethod.LAST_YEAR
    elif last_year is not None:
        share, method = last_year, PaceMethod.LAST_YEAR
    else:
        share, method = Decimal(last_day.day) / end.day, PaceMethod.DAYS
    expected = (done.target * share).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return Pace(expected, (done.net_sales - expected).quantize(Decimal("0.01"), ROUND_HALF_UP),
                (share * 100).quantize(Decimal("0.1"), ROUND_HALF_UP), method)


def _year_start(session: Session, access: CompanyAccess) -> int:
    return session.get(Company, access.company_id).year_start_month


def _place_text(scope: TargetScope, key: str | None) -> str:
    """El texto agrupado de una tienda o un vendedor, por su clave; el de la empresa, vacío."""
    wrong = _("el objetivo tiene que ser de una tienda o un vendedor de la lista")
    if scope is TargetScope.COMPANY:
        if key is not None:
            raise ValueError(wrong)
        return ""
    text = group_text(key or "", wrong)
    if text is None:                # «Sin tienda»: no se le puede pedir nada.
        raise ValueError(wrong)
    return text


def _places(session: Session, access: CompanyAccess) -> list[TargetPlace]:
    """Las tiendas y los vendedores de las ventas, y los que ya tienen objetivos aunque sus
    ventas ya no estén."""
    kept = set(session.execute(select(SalesTarget.scope, SalesTarget.place_key).distinct().where(
        SalesTarget.company_id == access.company_id,
        SalesTarget.scope != TargetScope.COMPANY)))
    sold = {found.dimension: found.values for found in origins.values(session, access=access)}
    result = []
    for scope, dimension in _PLACES.items():
        names = {value.key: value.name for value in sold.get(dimension, []) if value.name}
        with_targets = {group_key(text) for kind, text in kept if kind is scope}
        result += [TargetPlace(scope, key, names.get(key) or key.removeprefix("label:"),
                               key in with_targets) for key in sorted(names.keys() | with_targets)]
    return result


def _places_progress(session: Session, access: CompanyAccess, month: date,
                     targets: Sequence[SalesTarget]) -> list[PlaceProgress]:
    result = []
    for scope, dimension in _PLACES.items():
        rows = [row for row in targets if row.scope is scope]
        if not rows:
            continue
        blocks = origins.summary(session, access=access, dimension=dimension, date_from=month,
                                 date_to=month_end(month)).by_currency
        sold = {(b.currency, o.key): o for b in blocks for o in b.origins}
        names = {o.key: o.name for b in blocks for o in b.origins}
        items = []
        for row in rows:
            key = group_key(row.place_key)
            found = sold.get((row.currency, key))
            done = _progress(row.currency, row.amount, found.net_sales if found else Decimal("0"))
            items.append(PlaceProgress(
                done.currency, done.target, done.net_sales, done.percent, done.remaining,
                done.excess, scope, key, names.get(key) or row.place_key))
        result += sorted(items, key=lambda i: (i.currency, i.percent, i.key))
    return result


def _progress(currency: str, target: Decimal, sold: Decimal) -> Progress:
    zero = Decimal("0")
    return Progress(currency, target, sold, (sold / target * 100).quantize(Decimal("0.1")),
                    max(target - sold, zero), max(sold - target, zero))
