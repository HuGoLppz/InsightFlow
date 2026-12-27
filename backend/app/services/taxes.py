"""Resumen de impuestos por mes o trimestre, país y tipo (D101): una ayuda para la gestoría.

La base son las ventas netas del panel (D1), sin impuestos; las devoluciones, las anulaciones y
los descuentos restan. El tipo es el que trajo el archivo o dijo el perfil, y nunca se deduce
de los importes. Quedan aparte, y no como un 0 %:

- las líneas con impuesto pero sin saber su tipo: `rate` nulo, «Sin tipo»;
- las líneas de las que no se sabe el impuesto: «Sin impuesto indicado». Su importe no es una
  base: el archivo no dice si lleva el impuesto dentro.

La base y lo que no trae impuesto suman las ventas netas del panel.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, case, cast, func
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.places import EVERYWHERE, NO_COUNTRY, Place, country_key

_ZERO = Decimal("0")

DEFINITIONS = texts({
    "base": "Ventas netas sin impuestos: ventas menos anulaciones, devoluciones y descuentos, como en "
            "el panel. Solo las líneas de las que se sabe el impuesto.",
    "tax": "El impuesto de esas mismas líneas, el que trae el archivo o el calculado al importarlo. El "
           "de lo devuelto y lo anulado resta.",
    "rate": "El tipo que trae cada línea del archivo o el que indica su perfil. No se deduce de los "
            "importes: si no se sabe, la línea va en «Sin tipo». Las ventas importadas antes de que se "
            "guardara este dato no lo tienen.",
    "untaxed": "Ventas netas de las líneas sin impuesto indicado en el archivo ni en el perfil. No son "
               "ventas al 0 %, y su importe puede llevar el impuesto dentro.",
    "country": "El país que trae cada línea. Las que no lo traen van en «Sin país».",
    "shipping": "Los envíos, las comisiones y los ajustes no son ventas netas y no están en estas cifras. "
                "Los envíos se enseñan aparte porque también pueden llevar impuesto.",
    "rounding": "Se suma con todos los decimales guardados y se redondea al mostrarlo: sumar a mano las "
                "cifras redondeadas puede dar algún céntimo de diferencia.",
})


class TaxGranularity(StrEnum):
    MONTH = "month"
    QUARTER = "quarter"


@dataclass(frozen=True, slots=True)
class TaxFigures:
    base: Decimal
    tax: Decimal

    @property
    def total(self) -> Decimal:
        return self.base + self.tax


@dataclass(frozen=True, slots=True)
class RateTaxes(TaxFigures):
    rate: Decimal | None            # None: «Sin tipo».


@dataclass(frozen=True, slots=True)
class CountryTaxes(RateTaxes):
    country_key: str
    country_code: str | None
    country_label: str | None       # Solo sin código ISO.


@dataclass(frozen=True, slots=True)
class UntaxedSales:
    country_key: str
    country_code: str | None
    country_label: str | None
    net_sales: Decimal


@dataclass(frozen=True, slots=True)
class PeriodTaxes(TaxFigures):
    start: date                     # El día 1 del mes o del trimestre.
    untaxed: Decimal
    rows: list[CountryTaxes]
    untaxed_rows: list[UntaxedSales]


@dataclass(frozen=True, slots=True)
class CurrencyTaxes(TaxFigures):
    currency: str
    net_sales: Decimal              # Las del panel: base + untaxed.
    untaxed: Decimal
    shipping: Decimal
    shipping_tax: Decimal | None    # None: no se sabe el de alguno.
    rates: list[RateTaxes]
    periods: list[PeriodTaxes]


@dataclass(frozen=True, slots=True)
class TaxSummary:
    timezone: str
    date_from: date
    date_to: date
    granularity: TaxGranularity
    by_currency: list[CurrencyTaxes]


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            granularity: TaxGranularity = TaxGranularity.MONTH,
            place: Place = EVERYWHERE) -> TaxSummary:
    """Base, impuesto y total de cada periodo, país y tipo, por moneda. Solo los periodos con
    ventas, en orden; dentro, los países de más a menos y sus tipos de mayor a menor."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    start = cast(func.date_trunc(granularity.value,
                                 func.timezone(tz.key, SalesLine.transaction_date)), Date)
    label = case((SalesLine.country_code.is_(None), SalesLine.country_label))
    known = SalesLine.tax_amount.is_not(None)
    # Sin impuesto, el tipo da igual: todas van juntas.
    rate = case((known, SalesLine.tax_rate))
    rows = session.execute(
        lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(SalesLine.currency, start.label("start"), SalesLine.country_code,
                           label.label("label"), known.label("known"), rate.label("rate"),
                           func.sum(SalesLine.amount).label("net"),
                           func.sum(SalesLine.tax_amount).label("tax"))
        .group_by(SalesLine.currency, start, SalesLine.country_code, label, known, rate)).all()
    shipping = {row.currency: row for row in session.execute(
        lines.where(SalesLine.line_type == LineType.SHIPPING)
        .with_only_columns(SalesLine.currency, func.sum(SalesLine.amount).label("amount"),
                           func.sum(SalesLine.tax_amount).label("tax"),
                           func.count().filter(~known).label("unknown"))
        .group_by(SalesLine.currency))}

    result = []
    for currency in sorted({row.currency for row in rows}):
        found = [row for row in rows if row.currency == currency]
        taxed = [row for row in found if row.known]
        net = _sum(row.net for row in found)
        base = _sum(row.net for row in taxed)
        sent = shipping.get(currency)
        result.append(CurrencyTaxes(
            base=base, tax=_sum(row.tax for row in taxed), currency=currency, net_sales=net,
            untaxed=net - base, shipping=sent.amount if sent else _ZERO,
            shipping_tax=_ZERO if sent is None else None if sent.unknown else sent.tax,
            rates=_rates(taxed),
            periods=[_period(first, [row for row in found if row.start == first])
                     for first in sorted({row.start for row in found})]))
    return TaxSummary(tz.key, date_from, date_to, granularity, result)


def _period(start: date, found: list) -> PeriodTaxes:
    by_country: dict[str, list] = {}
    for row in found:
        by_country.setdefault(country_key(row.country_code, row.label), []).append(row)
    net = {key: _sum(row.net for row in rows) for key, rows in by_country.items()}
    rows, untaxed = [], []
    for key in sorted(by_country, key=lambda key: (key == NO_COUNTRY, -net[key], key)):
        for row in sorted(by_country[key], key=_by_rate):
            place = {"country_key": key, "country_code": row.country_code,
                     "country_label": row.label}
            if row.known:
                rows.append(CountryTaxes(base=row.net, tax=row.tax, rate=_plain(row.rate), **place))
            else:
                untaxed.append(UntaxedSales(net_sales=row.net, **place))
    return PeriodTaxes(base=_sum(row.base for row in rows), tax=_sum(row.tax for row in rows),
                       start=start, untaxed=_sum(row.net_sales for row in untaxed), rows=rows,
                       untaxed_rows=untaxed)


def _rates(taxed: list) -> list[RateTaxes]:
    by_rate: dict[Decimal | None, list] = {}
    for row in sorted(taxed, key=_by_rate):
        by_rate.setdefault(row.rate, []).append(row)
    return [RateTaxes(base=_sum(row.net for row in rows), tax=_sum(row.tax for row in rows),
                      rate=_plain(rate)) for rate, rows in by_rate.items()]


def _by_rate(row) -> tuple:
    """De mayor a menor tipo; al final, lo que no lo tiene."""
    return (row.rate is None, -(row.rate or _ZERO))


def _sum(amounts: Iterable[Decimal]) -> Decimal:
    return sum(amounts, _ZERO)


def _plain(rate: Decimal | None) -> Decimal | None:
    """21.0000 -> 21 y 5.5000 -> 5.5, sin exponente (10 no es «1E+1»)."""
    return None if rate is None else Decimal(f"{rate.normalize():f}")
