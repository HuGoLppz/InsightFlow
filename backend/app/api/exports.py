"""Exportar las tablas de los análisis a CSV o Excel (D72).

Cada tabla tiene su `…/export`, con los mismos filtros que su lista: la moneda, el periodo,
el lugar y el orden. Lleva todas las filas, no una página.
"""

from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response

from app.i18n import N_, _, day, percent
from app.api.analysis import CompareDep, PlaceDep, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import Company
from app.services import (categories, compare as comparing, export, geography, margins, origins, products, segmentation,
                          taxes, variants)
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

# Funciones, para que cada columna salga en el idioma de quien descarga.
def _currency_column() -> Column:
    return Column(_("Moneda"), Kind.TEXT)


def _net_sales_column() -> Column:
    return Column(_("Ventas netas"), Kind.AMOUNT)


def _units_column() -> Column:
    return Column(_("Unidades"), Kind.NUMBER)


def _country_columns() -> list[Column]:
    return [Column(_("País"), Kind.TEXT), Column(_("Código ISO"), Kind.TEXT)]


def _sales_columns(ask: "Export") -> list[Column]:
    return [_net_sales_column(), *ask.compared_columns, Column(_("Peso (%)"), Kind.NUMBER), Column(_("Pedidos"), Kind.NUMBER),
            Column(_("Clientes"), Kind.NUMBER)]

_CUSTOMER_ORDERS = {CustomerOrder.NET_SALES: N_("De más a menos ventas netas"),
                    CustomerOrder.ORDERS: N_("De más a menos pedidos"),
                    CustomerOrder.LAST_PURCHASE: N_("De la compra más reciente a la más antigua"),
                    CustomerOrder.CUSTOMER: N_("Por identificador")}


class Export:
    """Lo común a todas: el permiso, el formato y qué se pide."""

    def __init__(self, access: CompanyAccessDep, session: SessionDep, currency: str,
                 date_from: date, date_to: date, compare: CompareDep = None,
                 format: ExportFormat = ExportFormat.CSV) -> None:
        access.require(Permission.EXPORT)
        self.access, self.session, self.currency, self.format = access, session, currency, format
        self.date_from, self.date_to = date_from, date_to
        self.compare = compare
        self.other = or_422(lambda: compare.period(session, access, date_from, date_to)) if compare else None

    @property
    def period(self) -> dict:
        return {"access": self.access, "date_from": self.date_from, "date_to": self.date_to}

    @property
    def compared_columns(self) -> list[Column]:
        """Las ventas netas del otro periodo (D120), si se pide y lo cubren los datos."""
        if self.other is None or self.other.date_from is None:
            return []
        return comparing.columns(_("Ventas netas"), Kind.AMOUNT)

    def compared_cells(self, compared) -> tuple:
        return () if compared is None else (compared.previous, compared.change,
                                            comparing.rounded(compared.change_pct))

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
                (_("Empresa"), company.name),
                (_("Periodo"), _("Del {start} al {end}", start=day(self.date_from), end=day(self.date_to))),
                (_("Zona horaria"), company.timezone),
                (_("Lugar"), _place_name(place)),
                *_origin_names(place),
                (_("Moneda"), self.currency),
                *(comparing.described(self.other) if self.other else []),
                *(notes or []),
                (_("Exportado"), f"{day(now)} {now:%H:%M}"),
                *((_("Cómo se calcula"), text) for text in (definitions or {}).values())])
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
                                        order=order, place=place, limit=MAX_ROWS,
                                        compare=ask.compare))
        return Table(_("productos"), [Column(_("Código"), Kind.TEXT), Column(_("Producto"), Kind.TEXT),
                                   _units_column(), _net_sales_column(), *ask.compared_columns, *costs.columns, _currency_column()],
                     [(p.product_ref, p.product_name, p.units, p.net_sales, *ask.compared_cells(p.compared), *costs.cells(p.margin),
                       ask.currency) for p in items])
    by = {ProductOrder.UNITS: N_("De más a menos unidades"),
          ProductOrder.MARGIN: N_("De más a menos margen")}.get(order, N_("De más a menos ventas netas"))
    costs = _Costs(ask)
    return ask.respond(build, definitions=products.DEFINITIONS | costs.definitions, place=place,
                       notes=[(_("Orden"), _(by))])


@router.get("/categories/export", response_class=Response, responses=_FILES)
def export_categories(ask: ExportDep, place: PlaceDep):
    """Las categorías de una moneda, de más a menos ventas netas."""
    costs = _Costs(ask)

    def build() -> Table:
        block = ask.block(categories.categories(ask.session, **ask.period, place=place,
                                                     compare=ask.compare).by_currency)
        return Table(_("categorias"), [Column(_("Categoría"), Kind.TEXT), Column(_("Productos"), Kind.NUMBER),
                                    _units_column(), _net_sales_column(), *ask.compared_columns, Column(_("Peso (%)"), Kind.NUMBER), *costs.columns, _currency_column()],
                     [(c.category or _("Sin categoría"), c.products, c.units, c.net_sales, *ask.compared_cells(c.compared), c.share_pct,
                       *costs.cells(c.margin), ask.currency)
                      for c in (block.categories if block else [])])
    return ask.respond(build, definitions=categories.DEFINITIONS | costs.definitions,
                       place=place)


@router.get("/models/export", response_class=Response, responses=_FILES)
def export_models(ask: ExportDep, place: PlaceDep):
    """Los modelos de una moneda, de más a menos ventas netas (D124)."""
    costs = _Costs(ask)

    def build() -> Table:
        block = ask.block(variants.models(ask.session, **ask.period, place=place,
                                          compare=ask.compare).by_currency)
        return Table(_("modelos"), [Column(_("Modelo"), Kind.TEXT), Column(_("Productos"), Kind.NUMBER),
                                    _units_column(), _net_sales_column(), *ask.compared_columns,
                                    Column(_("Peso (%)"), Kind.NUMBER), *costs.columns, _currency_column()],
                     [(m.category or _("Sin modelo"), m.products, m.units, m.net_sales,
                       *ask.compared_cells(m.compared), m.share_pct, *costs.cells(m.margin), ask.currency)
                      for m in (block.categories if block else [])])
    return ask.respond(build, definitions=variants.DEFINITIONS | costs.definitions, place=place)


@router.get("/countries/export", response_class=Response, responses=_FILES)
def export_countries(ask: ExportDep):
    """Los países de una moneda, de más a menos ventas netas."""
    def build() -> Table:
        block = ask.block(geography.countries(ask.session, **ask.period, compare=ask.compare).by_currency)
        return Table(_("paises"), [*_country_columns(), *_sales_columns(ask), _currency_column()],
                     [(_country(c), c.country_code, c.net_sales, *ask.compared_cells(c.compared), c.share_pct, c.orders, c.customers,
                       ask.currency) for c in (block.countries if block else [])])
    return ask.respond(build, definitions=geography.DEFINITIONS)


@router.get("/regions/export", response_class=Response, responses=_FILES)
def export_regions(ask: ExportDep):
    """Las regiones de una moneda, con su país, de más a menos ventas netas."""
    def build() -> Table:
        block = ask.block(geography.regions(ask.session, **ask.period, compare=ask.compare).by_currency)
        return Table(_("regiones"), [Column(_("Región"), Kind.TEXT), *_country_columns(), *_sales_columns(ask), _currency_column()],
                     [(r.region or _("Sin región"), _country(r), r.country_code, r.net_sales, *ask.compared_cells(r.compared),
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
            rows += [(when, _country(r), r.country_code, _("Sin impuesto indicado"), None, None, None,
                      r.net_sales, ask.currency) for r in period.untaxed_rows]
        return Table(_("impuestos"), [
            Column(_("Periodo"), Kind.TEXT), *_country_columns(), Column(_("Tipo de impuesto"), Kind.TEXT),
            Column(_("Base (ventas netas)"), Kind.AMOUNT), Column(_("Impuesto"), Kind.AMOUNT),
            Column(_("Total con impuesto"), Kind.AMOUNT),
            Column(_("Ventas sin impuesto indicado"), Kind.AMOUNT), _currency_column()], rows)
    return ask.respond(build, definitions=taxes.DEFINITIONS, place=place, notes=[
        (_("Qué es"), _("Una ayuda para la gestoría. No es una declaración de impuestos."))])


def _tax_period(start: date, granularity: TaxGranularity) -> str:
    """«2026-03» o «2026-T1»: se ordenan solos."""
    if granularity is TaxGranularity.MONTH:
        return f"{start:%Y-%m}"
    return _("{year}-T{quarter}", year=start.year, quarter=(start.month + 2) // 3)


def _rate(rate) -> str:
    if rate is None:
        return _("Sin tipo")
    return percent(rate, max(0, -rate.as_tuple().exponent))


_PLURALS = {Dimension.STORE: N_("tiendas"), Dimension.CHANNEL: N_("canales"),
            Dimension.SELLER: N_("vendedores"), Dimension.SUPPLIER: N_("proveedores"),
            Dimension.BRAND: N_("marcas"),
            Dimension.PAYMENT_METHOD: N_("formas de pago")}


@router.get("/origins/export", response_class=Response, responses=_FILES)
def export_origins(ask: ExportDep, place: PlaceDep, dimension: Dimension):
    """Los valores de una dimensión (tiendas, vendedores, marcas…) en una moneda, de más a menos
    ventas netas."""
    costs = _Costs(ask)

    def build() -> Table:
        block = ask.block(origins.summary(ask.session, **ask.period, dimension=dimension,
                                          place=place, compare=ask.compare).by_currency)
        return Table(_(_PLURALS[dimension]),
                     [Column(dimension.label, Kind.TEXT), _net_sales_column(), *ask.compared_columns, Column(_("Peso (%)"), Kind.NUMBER),
                      Column(_("Pedidos"), Kind.NUMBER), _units_column(), Column(_("Importe medio"), Kind.AMOUNT),
                      Column(_("Clientes"), Kind.NUMBER), *costs.columns, _currency_column()],
                     [(o.name or dimension.missing, o.net_sales, *ask.compared_cells(o.compared), o.share_pct, o.orders, o.units,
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
    names = or_422(lambda: segmentation.segment_names(
        ask.session, **ask.period, currency=ask.currency, place=place))

    def build() -> Table:
        items = _whole(segmentation.segment_customers(
            ask.session, **ask.period, currency=ask.currency, segment=segment, order=order,
            place=place, limit=MAX_ROWS, compare=ask.compare))
        scores = [*(Column(name, Kind.NUMBER) for name in ("R", "F", "M")), Column(_("Grupo"), Kind.TEXT)]
        return Table(_("clientes") if segment is None
                     else _("clientes-segmento-{segment}", segment=segment),
                     [Column(_("Cliente"), Kind.TEXT), Column(_("Última compra"), Kind.DATE),
                      Column(_("Días desde la última compra"), Kind.NUMBER),
                      Column(_("Pedidos"), Kind.NUMBER), _net_sales_column(), *ask.compared_columns, *scores, _currency_column()],
                     [(c.customer_ref, c.last_purchase, c.recency_days, c.frequency, c.monetary, *ask.compared_cells(c.compared),
                       c.r_score, c.f_score, c.m_score, names.get(c.segment, ""), ask.currency) for c in items])
    return ask.respond(build, definitions=segmentation.DEFINITIONS, place=place, notes=[
        (_("Orden"), _(_CUSTOMER_ORDERS[order])),
        (_("Grupo"), _("Todos") if segment is None else names.get(segment, str(segment)))])


class _Costs:
    """Las columnas de coste y margen (D79): solo si la empresa tiene algún coste."""

    def __init__(self, ask: Export) -> None:
        self.present = margins.has_costs(ask.session, ask.access)
        self.columns = [Column(_("Coste"), Kind.AMOUNT), Column(_("Margen"), Kind.AMOUNT),
                        Column(_("Margen (%)"), Kind.NUMBER),
                        Column(_("Ventas con coste (%)"), Kind.NUMBER)] if self.present else []
        self.definitions = margins.definitions(self.present)

    def cells(self, margin) -> tuple:
        if not self.present:
            return ()
        return margin.cost, margin.margin, margin.margin_pct, margin.coverage_pct


def _whole(page) -> list:
    if page.next_cursor is not None:
        raise ValueError(_("hay más de {max} filas y no caben en una hoja: acorta el periodo o filtra por "
                           "país", max=MAX_ROWS))
    return page.items


def _country(row) -> str:
    """El nombre de un país, o el texto del archivo si no tiene código ISO (D36)."""
    return country_name(row.country_code) if row.country_code else row.country_label or _("Sin país")


def _origin_names(place: Place) -> list[tuple[str, str]]:
    """La tienda, el canal, la marca… a los que se limita: («Tienda», «Sin tienda»)."""
    return [(dimension.label, dimension.missing if key == NO_TEXT else key.removeprefix("label:"))
            for dimension, key in place.origins()]


def _place_name(place: Place) -> str:
    if place.country is None:
        return _("Todos los países")
    label = place.country.removeprefix("label:")
    country = (_("Sin país") if place.country == NO_COUNTRY
               else label if place.country.startswith("label:") else country_name(label))
    if place.region is None:
        return country
    region = _("Sin región") if place.region == NO_TEXT else place.region.removeprefix("label:")
    return _("{country}, región: {region}", country=country, region=region)
