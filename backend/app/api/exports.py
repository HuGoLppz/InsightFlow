"""Exportar las tablas de los análisis a CSV o Excel (D72).

Cada tabla tiene su `…/export`, con los mismos filtros que su lista: la moneda, el periodo,
el lugar y el orden. Lleva todas las filas, no una página.
"""

from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response

from app.api.analysis import PlaceDep, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import Company
from app.services import (categories, export, geography, margins, origins, products, segmentation,
                          taxes)
from app.services.access import Permission
from app.services.export import MAX_ROWS, Column, ExportFormat, Kind, Table
from app.services.imports.countries import country_name
from app.services.places import EVERYWHERE, NO_COUNTRY, NO_TEXT, Dimension, Place
from app.services.products import ProductOrder
from app.services.segmentation import CustomerOrder
from app.services.taxes import TaxGranularity

router = APIRouter(prefix="/companies/{company_id}", tags=["exportar"])

_FILES = {200: {"description": "El archivo", "content": {
    media.split(";")[0]: {"schema": {"type": "string", "format": "binary"}}
    for media in export.MEDIA_TYPES.values()}}}

_CURRENCY = Column("Moneda", Kind.TEXT)
_NET_SALES = Column("Ventas netas", Kind.AMOUNT)
_SHARE = Column("Peso (%)", Kind.NUMBER)
_UNITS = Column("Unidades", Kind.NUMBER)
_COUNTRY = [Column("País", Kind.TEXT), Column("Código ISO", Kind.TEXT)]
_SALES = [_NET_SALES, _SHARE, Column("Pedidos", Kind.NUMBER), Column("Clientes", Kind.NUMBER)]

_CUSTOMER_ORDERS = {CustomerOrder.NET_SALES: "De más a menos ventas netas",
                    CustomerOrder.ORDERS: "De más a menos pedidos",
                    CustomerOrder.LAST_PURCHASE: "De la compra más reciente a la más antigua",
                    CustomerOrder.CUSTOMER: "Por identificador"}


class Export:
    """Lo común a todas: el permiso, el formato y qué se pide."""

    def __init__(self, access: CompanyAccessDep, session: SessionDep, currency: str,
                 date_from: date, date_to: date,
                 format: ExportFormat = ExportFormat.CSV) -> None:
        access.require(Permission.EXPORT)
        self.access, self.session, self.currency, self.format = access, session, currency, format
        self.date_from, self.date_to = date_from, date_to

    @property
    def period(self) -> dict:
        return {"access": self.access, "date_from": self.date_from, "date_to": self.date_to}

    def block(self, by_currency: list):
        """Lo de la moneda pedida, o None si no tiene ventas."""
        return next((b for b in by_currency if b.currency == self.currency), None)

    def respond(self, build: Callable[[], Table], *, definitions: dict[str, str] | None = None,
                place: Place = EVERYWHERE, notes: list[tuple[str, str]] | None = None) -> Response:
        table = or_422(build)
        company = self.session.get(Company, self.access.company_id)
        if self.format is ExportFormat.CSV:
            content = export.to_csv(table)
        else:
            now = datetime.now(ZoneInfo(company.timezone))
            content = export.to_xlsx(table, [
                ("Empresa", company.name),
                ("Periodo", f"Del {self.date_from:%d/%m/%Y} al {self.date_to:%d/%m/%Y}"),
                ("Zona horaria", company.timezone),
                ("Lugar", _place_name(place)),
                *_origin_names(place),
                ("Moneda", self.currency),
                *(notes or []),
                ("Exportado", f"{now:%d/%m/%Y %H:%M}"),
                *(("Cómo se calcula", text) for text in (definitions or {}).values())])
        name = export.file_name([company.name, table.name, self.currency, f"{self.date_from}",
                                 f"{self.date_to}", place.country, place.region,
                                 *(name for _, name in _origin_names(place))], self.format.value)
        return Response(content, media_type=export.MEDIA_TYPES[self.format], headers={
            "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


ExportDep = Annotated[Export, Depends()]


@router.get("/products/export", response_class=Response, responses=_FILES)
def export_products(ask: ExportDep, place: PlaceDep,
                    order: Literal["net_sales", "units", "margin"] = "net_sales"):
    """Los productos de una moneda, de más a menos ventas netas o unidades."""
    order = ProductOrder(order)
    def build() -> Table:
        items = _whole(products.ranking(ask.session, **ask.period, currency=ask.currency,
                                        order=order, place=place, limit=MAX_ROWS))
        return Table("productos", [Column("Código", Kind.TEXT), Column("Producto", Kind.TEXT),
                                   _UNITS, _NET_SALES, *costs.columns, _CURRENCY],
                     [(p.product_ref, p.product_name, p.units, p.net_sales, *costs.cells(p.margin),
                       ask.currency) for p in items])
    by = {ProductOrder.UNITS: "unidades", ProductOrder.MARGIN: "margen"}.get(order, "ventas netas")
    costs = _Costs(ask)
    return ask.respond(build, definitions=products.DEFINITIONS | costs.definitions, place=place,
                       notes=[("Orden", f"De más a menos {by}")])


@router.get("/categories/export", response_class=Response, responses=_FILES)
def export_categories(ask: ExportDep, place: PlaceDep):
    """Las categorías de una moneda, de más a menos ventas netas."""
    costs = _Costs(ask)

    def build() -> Table:
        block = ask.block(categories.categories(ask.session, **ask.period, place=place).by_currency)
        return Table("categorias", [Column("Categoría", Kind.TEXT), Column("Productos", Kind.NUMBER),
                                    _UNITS, _NET_SALES, _SHARE, *costs.columns, _CURRENCY],
                     [(c.category or "Sin categoría", c.products, c.units, c.net_sales, c.share_pct,
                       *costs.cells(c.margin), ask.currency)
                      for c in (block.categories if block else [])])
    return ask.respond(build, definitions=categories.DEFINITIONS | costs.definitions,
                       place=place)


@router.get("/countries/export", response_class=Response, responses=_FILES)
def export_countries(ask: ExportDep):
    """Los países de una moneda, de más a menos ventas netas."""
    def build() -> Table:
        block = ask.block(geography.countries(ask.session, **ask.period).by_currency)
        return Table("paises", [*_COUNTRY, *_SALES, _CURRENCY],
                     [(_country(c), c.country_code, c.net_sales, c.share_pct, c.orders, c.customers,
                       ask.currency) for c in (block.countries if block else [])])
    return ask.respond(build, definitions=geography.DEFINITIONS)


@router.get("/regions/export", response_class=Response, responses=_FILES)
def export_regions(ask: ExportDep):
    """Las regiones de una moneda, con su país, de más a menos ventas netas."""
    def build() -> Table:
        block = ask.block(geography.regions(ask.session, **ask.period).by_currency)
        return Table("regiones", [Column("Región", Kind.TEXT), *_COUNTRY, *_SALES, _CURRENCY],
                     [(r.region or "Sin región", _country(r), r.country_code, r.net_sales,
                       r.share_pct, r.orders, r.customers, ask.currency)
                      for r in (block.regions if block else [])])
    return ask.respond(build, definitions=geography.REGION_DEFINITIONS)


@router.get("/taxes/export", response_class=Response, responses=_FILES)
def export_taxes(ask: ExportDep, place: PlaceDep, granularity: TaxGranularity = TaxGranularity.MONTH):
    """El resumen de impuestos de una moneda por mes o trimestre, país y tipo (D101). Las ventas sin
    impuesto indicado van en su propia columna, para que nadie las sume a la base."""
    def build() -> Table:
        block = ask.block(taxes.summary(ask.session, **ask.period, granularity=granularity,
                                        place=place).by_currency)
        rows = []
        for period in block.periods if block else []:
            when = _tax_period(period.start, granularity)
            rows += [(when, _country(r), r.country_code, _rate(r.rate), r.base, r.tax, r.total, None,
                      ask.currency) for r in period.rows]
            rows += [(when, _country(r), r.country_code, "Sin impuesto indicado", None, None, None,
                      r.net_sales, ask.currency) for r in period.untaxed_rows]
        return Table("impuestos", [
            Column("Periodo", Kind.TEXT), *_COUNTRY, Column("Tipo de impuesto", Kind.TEXT),
            Column("Base (ventas netas)", Kind.AMOUNT), Column("Impuesto", Kind.AMOUNT),
            Column("Total con impuesto", Kind.AMOUNT),
            Column("Ventas sin impuesto indicado", Kind.AMOUNT), _CURRENCY], rows)
    return ask.respond(build, definitions=taxes.DEFINITIONS, place=place, notes=[
        ("Qué es", "Una ayuda para la gestoría. No es una declaración de impuestos.")])


def _tax_period(start: date, granularity: TaxGranularity) -> str:
    """«2026-03» o «2026-T1»: se ordenan solos."""
    if granularity is TaxGranularity.MONTH:
        return f"{start:%Y-%m}"
    return f"{start.year}-T{(start.month + 2) // 3}"


def _rate(rate) -> str:
    return "Sin tipo" if rate is None else f"{rate} %".replace(".", ",")


_PLURALS = {Dimension.STORE: "tiendas", Dimension.CHANNEL: "canales",
            Dimension.SELLER: "vendedores", Dimension.SUPPLIER: "proveedores",
            Dimension.BRAND: "marcas",
            Dimension.PAYMENT_METHOD: "formas de pago"}


@router.get("/origins/export", response_class=Response, responses=_FILES)
def export_origins(ask: ExportDep, place: PlaceDep, dimension: Dimension):
    """Los valores de una dimensión (tiendas, vendedores, marcas…) en una moneda, de más a menos
    ventas netas."""
    costs = _Costs(ask)

    def build() -> Table:
        block = ask.block(origins.summary(ask.session, **ask.period, dimension=dimension,
                                          place=place).by_currency)
        return Table(_PLURALS[dimension],
                     [Column(dimension.label, Kind.TEXT), _NET_SALES, _SHARE,
                      Column("Pedidos", Kind.NUMBER), _UNITS, Column("Importe medio", Kind.AMOUNT),
                      Column("Clientes", Kind.NUMBER), *costs.columns, _CURRENCY],
                     [(o.name or dimension.missing, o.net_sales, o.share_pct, o.orders, o.units,
                       o.average_order_value, o.customers, *costs.cells(o.margin), ask.currency)
                      for o in (block.origins if block else [])])
    return ask.respond(build, definitions=origins.definitions(dimension) | costs.definitions,
                       place=place)


@router.get("/segments/customers/export", response_class=Response, responses=_FILES)
def export_customers(ask: ExportDep, place: PlaceDep,
                     segment: Annotated[int | None, Query(ge=1)] = None,
                     order: Literal["net_sales", "orders", "last_purchase", "customer"] = "net_sales"):
    """Los clientes del RFM de una moneda con su segmento, en el orden de su lista."""
    order = CustomerOrder(order)
    def build() -> Table:
        items = _whole(segmentation.segment_customers(
            ask.session, **ask.period, currency=ask.currency, segment=segment, order=order,
            place=place, limit=MAX_ROWS))
        scores = [Column(name, Kind.NUMBER) for name in ("R", "F", "M", "Segmento")]
        return Table("clientes" if segment is None else f"clientes-segmento-{segment}",
                     [Column("Cliente", Kind.TEXT), Column("Última compra", Kind.DATE),
                      Column("Días desde la última compra", Kind.NUMBER),
                      Column("Pedidos", Kind.NUMBER), _NET_SALES, *scores, _CURRENCY],
                     [(c.customer_ref, c.last_purchase, c.recency_days, c.frequency, c.monetary,
                       c.r_score, c.f_score, c.m_score, c.segment, ask.currency) for c in items])
    return ask.respond(build, definitions=segmentation.DEFINITIONS, place=place, notes=[
        ("Orden", _CUSTOMER_ORDERS[order]),
        ("Segmento", "Todos" if segment is None else f"Solo el {segment}")])


class _Costs:
    """Las columnas de coste y margen (D79): solo si la empresa tiene algún coste."""

    def __init__(self, ask: Export) -> None:
        self.present = margins.has_costs(ask.session, ask.access)
        self.columns = [Column("Coste", Kind.AMOUNT), Column("Margen", Kind.AMOUNT),
                        Column("Margen (%)", Kind.NUMBER),
                        Column("Ventas con coste (%)", Kind.NUMBER)] if self.present else []
        self.definitions = margins.definitions(self.present)

    def cells(self, margin) -> tuple:
        if not self.present:
            return ()
        return margin.cost, margin.margin, margin.margin_pct, margin.coverage_pct


def _whole(page) -> list:
    if page.next_cursor is not None:
        raise ValueError(f"hay más de {MAX_ROWS} filas y no caben en una hoja: acorta el periodo "
                         "o filtra por país")
    return page.items


def _country(row) -> str:
    """El nombre de un país, o el texto del archivo si no tiene código ISO (D36)."""
    return country_name(row.country_code) if row.country_code else row.country_label or "Sin país"


def _origin_names(place: Place) -> list[tuple[str, str]]:
    """La tienda, el canal, la marca… a los que se limita: («Tienda», «Sin tienda»)."""
    return [(dimension.label, dimension.missing if key == NO_TEXT else key.removeprefix("label:"))
            for dimension, key in place.origins()]


def _place_name(place: Place) -> str:
    if place.country is None:
        return "Todos los países"
    label = place.country.removeprefix("label:")
    country = ("Sin país" if place.country == NO_COUNTRY
               else label if place.country.startswith("label:") else country_name(label))
    if place.region is None:
        return country
    region = "Sin región" if place.region == NO_TEXT else place.region.removeprefix("label:")
    return f"{country}, región: {region}"
