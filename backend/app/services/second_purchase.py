"""De la primera a la segunda compra (IMPROVEMENTS.md, mejora 38; D100).

- Primera compra: la de D37, el primer día con una venta del cliente en la moneda, en toda la
  historia confirmada. Segunda: la primera venta en un día distinto, en la zona de la empresa.
- Entran los clientes cuya primera compra cae en el periodo.
- «A los N días» solo cuenta a quienes han tenido N días hasta el último día con datos.
- Con menos de 10 clientes no hay porcentaje, mediana ni reparto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median

from sqlalchemy import Date, and_, cast, func, select, tuple_
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, more_work_memory, share
from app.services.cohorts import MIN_CUSTOMERS
from app.services.imports.canonical import LineType
from app.services.new_customers import SHORT_HISTORY_DAYS
from app.services.places import EVERYWHERE, Place
from app.services.products import ranked_names

HORIZONS = (30, 60, 90, 365)
PRODUCT_HORIZON = 90
BUCKETS = ((1, 30), (31, 60), (61, 90), (91, 180), (181, 365), (366, None))
MAX_FIRST_PRODUCTS = 20
MAX_SECOND_PRODUCTS = 10

DEFINITIONS = texts({
    "first": "Primera compra: el primer día con una venta del cliente en esta moneda, en toda la "
             "historia confirmada (D37). Entran los clientes identificados cuya primera compra cae "
             "en el periodo elegido. Las devoluciones no son compras.",
    "second": "Segunda compra: la primera venta en un día distinto, en la zona horaria de la "
              "empresa. Varios pedidos el mismo día cuentan como una sola compra.",
    "horizons": "De los clientes que ya han tenido ese tiempo hasta el último día con datos, qué "
                "parte volvió dentro de él. Con menos de {min_customers} no hay porcentaje: uno "
                "solo lo cambiaría demasiado.",
    "days": "Días entre la primera y la segunda compra, solo de quienes han vuelto. La mediana "
            "deja a la mitad por debajo y a la mitad por encima. Los clientes recientes aún no "
            "han podido tardar mucho.",
    "products": "De quienes compraron cada producto el primer día, qué parte volvió en "
                "{product_horizon} días, frente a la de todos. Solo productos con "
                "{min_customers} clientes o más.",
    "cause": "Que vayan juntos no quiere decir que el producto sea la causa de que vuelvan.",
    "next": "Qué compran el día de su segunda compra quienes han vuelto, y qué parte de ellos.",
    "history": "Nadie sabe qué compró un cliente antes del primer día con datos: si antes del "
               "periodo hay menos de {history_days} días de historia, muchos de estos "
               "«primeros pedidos» pueden no serlo.",
}, min_customers=MIN_CUSTOMERS, product_horizon=PRODUCT_HORIZON, history_days=SHORT_HISTORY_DAYS)


@dataclass(frozen=True, slots=True)
class Horizon:
    days: int
    customers: int                  # Los que ya han tenido ese tiempo.
    returned: int
    share_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class Bucket:
    from_days: int
    to_days: int | None
    customers: int
    share_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class FirstProduct:
    product_ref: str
    product_name: str | None
    customers: int                  # Los que han tenido 90 días.
    returned: int
    share_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class SecondProduct:
    product_ref: str
    product_name: str | None
    customers: int
    share_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class SecondPurchase:
    last_day: date | None
    history_from: date | None
    short_history: bool
    customers: int
    returned: int
    horizons: list[Horizon]
    median_days: Decimal | None
    distribution: list[Bucket]
    average_pct: Decimal | None     # A 90 días, de todos: con lo que se comparan los productos.
    first_products: list[FirstProduct]
    second_products: list[SecondProduct]


def _empty(last_day: date | None) -> SecondPurchase:
    return SecondPurchase(last_day, None, False, 0, 0,
                          [Horizon(days, 0, 0, None) for days in HORIZONS], None, [], None, [], [])


def _share(part: int, whole: int) -> Decimal | None:
    return share(Decimal(part), Decimal(whole)) if whole >= MIN_CUSTOMERS else None


def second_purchase(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
                    date_to: date, place: Place = EVERYWHERE) -> SecondPurchase:
    indicators.check_period(date_from, date_to)
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return _empty(None)
    last_day = covered.last_day
    more_work_memory(session)
    tz, lines = lines_in_period(session, access, covered.first_day, last_day, place)
    local_day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    sales = lines.where(SalesLine.currency == currency, SalesLine.line_type == LineType.SALE,
                        SalesLine.customer_ref.is_not(None))
    # Los identificadores se comparan byte a byte: ordenarlos según el idioma es mucho más lento.
    ref = SalesLine.customer_ref.collate("C")

    # Una sola pasada: los dos primeros días de compra de cada cliente con sus productos, y de
    # ahí, cuántos hay con cada par de fechas y cuántos con cada producto. Sin cruzar tablas: el
    # planificador calcula mal cuántos clientes entran y el cruce no termina.
    ranked_days = sales.with_only_columns(
        ref.label("ref"), local_day.label("day"),
        SalesLine.product_ref.collate("C").label("product"),
        func.dense_rank().over(partition_by=ref, order_by=local_day).label("n")
    ).subquery("ranked_days")
    bought = (select(ranked_days.c.ref, ranked_days.c.day, ranked_days.c.product, ranked_days.c.n)
              .where(ranked_days.c.n <= 2).distinct().subquery("bought"))
    dated = select(
        bought.c.product, bought.c.n,
        func.min(bought.c.day).over(partition_by=bought.c.ref).label("first"),
        func.max(bought.c.day).over(partition_by=bought.c.ref).label("last"),
        # 1 en una sola fila de cada cliente: para contar clientes y no líneas.
        func.row_number().over(partition_by=bought.c.ref).label("row")).subquery("dated")
    in_time = (cast(last_day, Date) - dated.c.first) >= PRODUCT_HORIZON
    came_back = and_(dated.c.last > dated.c.first,
                     (dated.c.last - dated.c.first) <= PRODUCT_HORIZON)
    first_day = dated.c.n == 1
    by_product = tuple_(dated.c.product)
    by_dates = tuple_(dated.c.first, dated.c.last)
    found = session.execute(
        select(func.grouping(dated.c.product), dated.c.product, dated.c.first, dated.c.last,
               func.count().filter(dated.c.row == 1),
               func.count().filter(first_day, in_time),
               func.count().filter(first_day, in_time, came_back),
               func.count().filter(dated.c.n == 2))
        .where(dated.c.first >= date_from, dated.c.first <= date_to)
        .group_by(func.grouping_sets(by_product, by_dates))).all()
    pairs = [(first, last if last > first else None, customers)
             for of_dates, _, first, last, customers, *_ in found if of_dates]
    if not pairs:
        return _empty(last_day)

    since = indicators.first_day_in(session, access=access, currency=currency)
    horizons = []
    for limit in HORIZONS:
        eligible = back = 0
        for first, second, count in pairs:
            if (last_day - first).days >= limit:
                eligible += count
                if second is not None and (second - first).days <= limit:
                    back += count
        horizons.append(Horizon(limit, eligible, back, _share(back, eligible)))
    gaps = sorted(gap for first, second, count in pairs if second is not None
                  for gap in [(second - first).days] * count)
    total, returned = sum(count for *_, count in pairs), len(gaps)
    distribution, middle = [], None
    if returned >= MIN_CUSTOMERS:
        half = median(gaps)     # Entero, o acabado en ,5.
        middle = Decimal(int(half)) if half == int(half) else Decimal(str(half))
        for low, high in BUCKETS:
            count = sum(1 for gap in gaps if gap >= low and (high is None or gap <= high))
            distribution.append(Bucket(low, high, count, _share(count, returned)))
    average = next(h.share_pct for h in horizons if h.days == PRODUCT_HORIZON)

    products = [(product, eligible, back, again)
                for of_dates, product, _, _, _, eligible, back, again in found
                if not of_dates and product is not None]
    first_rows = sorted((row[:3] for row in products if row[1] >= MIN_CUSTOMERS),
                        key=lambda row: (-row[1], row[0]))[:MAX_FIRST_PRODUCTS]
    second_rows = sorted(((product, again) for product, _, _, again in products
                          if again and returned >= MIN_CUSTOMERS),
                         key=lambda row: (-row[1], row[0]))[:MAX_SECOND_PRODUCTS]

    product_lines = sales.where(SalesLine.product_ref.is_not(None))
    refs = [row[0] for row in first_rows] + [row[0] for row in second_rows]
    names = {}
    if refs:
        ranked = ranked_names(product_lines.where(SalesLine.product_ref.in_(refs)))
        names = dict(session.execute(
            select(ranked.c.ref, ranked.c.name).where(ranked.c.position == 1)).all())

    return SecondPurchase(
        last_day, since, (date_from - since).days < SHORT_HISTORY_DAYS, total, returned,
        horizons, middle, distribution, average,
        [FirstProduct(ref, names.get(ref), total, back, _share(back, total))
         for ref, total, back in first_rows],
        [SecondProduct(ref, names.get(ref), total, _share(total, returned))
         for ref, total in second_rows])
