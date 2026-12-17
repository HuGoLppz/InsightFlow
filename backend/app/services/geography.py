"""Ventas por país (InsightFlow.md §7.3, D36).

Los países se agrupan por código ISO 3166-1 cuando la línea lo tiene; sin código,
cada texto original es su propio grupo, y las líneas sin país van juntas. Cada
grupo tiene una clave de texto que la API usa para pedir su evolución o para
filtrar los productos de un país:

    «IE»                     código ISO
    «label:Channel Islands»  sin código ISO: el texto tal como venía
    «none»                   sin país

Las ventas netas son las de D1, con descuentos: un descuento es de un documento,
y el documento tiene país, así que la suma de los países es la del panel.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import filled_series, lines_in_period, local_period_start, share
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, Granularity

NO_COUNTRY = "none"
_LABEL = "label:"

DEFINITIONS = {
    "country": "Por código ISO cuando el archivo lo permite (EIRE e Ireland van juntos). Sin "
               "código ISO, cada texto original es su propio grupo; las líneas sin país, en "
               "«Sin país» (D36).",
    "net_sales": "Ventas + anulaciones + devoluciones + descuentos (D1), como en el panel: la "
                 "suma de los países es el total de la moneda.",
    "share": "Ventas netas del país / ventas netas de la moneda × 100. Sin porcentaje si el "
             "total es 0 o negativo.",
    "orders": "Documentos distintos con al menos una venta en el país. Sin dato si alguna venta "
              "del país no tiene número de documento.",
    "customers": "Clientes identificados con al menos una venta en el país.",
}


@dataclass(frozen=True, slots=True)
class CountrySales:
    key: str
    country_code: str | None
    country_label: str | None       # Solo en los grupos sin código ISO.
    net_sales: Decimal
    share_pct: Decimal | None
    orders: int | None
    customers: int


@dataclass(frozen=True, slots=True)
class CurrencyCountries:
    currency: str
    net_sales: Decimal
    countries: list[CountrySales]


@dataclass(frozen=True, slots=True)
class CountrySummary:
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyCountries]


def country_key(code: str | None, label: str | None) -> str:
    if code:
        return code
    return _LABEL + label if label else NO_COUNTRY


def country_filter(key: str):
    """La condición de SQL de las líneas de un país, a partir de su clave."""
    if key == NO_COUNTRY:
        return SalesLine.country_code.is_(None) & SalesLine.country_label.is_(None)
    if key.startswith(_LABEL):
        label = key.removeprefix(_LABEL)
        if not label:
            raise ValueError("el país no es válido: usa una clave de la lista de países")
        return SalesLine.country_code.is_(None) & (SalesLine.country_label == label)
    if not key:
        raise ValueError("el país no es válido: usa una clave de la lista de países")
    return SalesLine.country_code == key


def countries(session: Session, *, access: CompanyAccess, date_from: date,
              date_to: date) -> CountrySummary:
    """Ventas netas, pedidos y clientes de cada país del periodo, por moneda."""
    tz, lines = lines_in_period(session, access, date_from, date_to)
    is_sale = SalesLine.line_type == LineType.SALE
    rows = session.execute(
        lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(
            SalesLine.currency, SalesLine.country_code,
            func.max(SalesLine.country_label).label("label"),
            func.sum(SalesLine.amount).label("net"),
            func.count(SalesLine.document_id.distinct()).filter(is_sale).label("orders"),
            func.count().filter(is_sale, SalesLine.document_id.is_(None)).label("without_doc"),
            func.count(SalesLine.customer_ref.distinct()).filter(is_sale).label("customers"))
        .group_by(SalesLine.currency, SalesLine.country_code,
                  # Con código ISO, todos los textos juntos; sin él, uno por texto.
                  func.coalesce(SalesLine.country_code, SalesLine.country_label))
    ).all()

    by_currency: dict[str, list] = {}
    for row in rows:
        by_currency.setdefault(row.currency, []).append(row)
    result = []
    for currency in sorted(by_currency):
        group = by_currency[currency]
        total = sum((Decimal(r.net) for r in group), Decimal("0"))
        items = [CountrySales(
            key=country_key(r.country_code, r.label),
            country_code=r.country_code,
            country_label=None if r.country_code else r.label,
            net_sales=Decimal(r.net),
            share_pct=share(Decimal(r.net), total),
            orders=None if r.without_doc else r.orders,
            customers=r.customers) for r in group]
        items.sort(key=lambda c: (-c.net_sales, c.key == NO_COUNTRY, c.key))
        result.append(CurrencyCountries(currency, total, items))
    return CountrySummary(tz.key, date_from, date_to, result)


def country_evolution(session: Session, *, access: CompanyAccess, currency: str, country: str,
                      date_from: date, date_to: date,
                      granularity: Granularity) -> list[tuple[date, Decimal]]:
    """Ventas netas de un país por día, semana o mes; los periodos sin ventas, con 0."""
    condition = country_filter(country)
    tz, lines = lines_in_period(session, access, date_from, date_to)
    start = local_period_start(granularity, tz)
    rows = session.execute(
        lines.where(SalesLine.line_type.in_(NET_SALES_TYPES), SalesLine.currency == currency,
                    condition)
        .with_only_columns(start, func.sum(SalesLine.amount))
        .group_by(start)).all()
    return filled_series(rows, date_from, date_to, granularity)
