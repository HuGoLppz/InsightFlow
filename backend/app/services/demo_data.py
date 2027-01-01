"""Los datos inventados de la demostración: «Lindera Moda», una marca de ropa que no existe.

Vende en tres sitios, y cada uno exporta a su manera, así que cada uno lleva su perfil:

- tres tiendas con TPV: CSV en cp1252, con «;», coma decimal, un título encima e IVA incluido;
- la tienda online: CSV en inglés, con los datos del pedido solo en su primera fila;
- el mayorista: Excel sin IVA, con portes y abonos.

Son 30 meses hasta el último día. Los siete últimos van en archivos aparte, para importarlos
delante del público. La semilla es fija: el mismo último día da siempre las mismas ventas.

Lleva dentro cosas que encontrar: una tienda que abre, otra que cierra por obras, un vestido que
se devuelve mucho, un pedido de abrigos que vuelve por defectuoso, clientes mayoristas que compran menos o se van, modelos que se dejan de vender
y tallas agotadas. No hay nombres de clientes; los correos son de `example.com`, que no existe.
"""

from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo

from openpyxl import Workbook

from app.services.imports.profile import ClassificationRule as Rule
from app.services.imports.profile import ImportProfile

SEED = 2030
MONTHS = 30
_STOCK_DAYS = 90            # Con las ventas de estos días se calculan las existencias.
LIVE_DAYS = 7               # Los últimos días, que van en los archivos «de esta semana».
TIMEZONE = "Europe/Madrid"
CURRENCY = "EUR"
_CENT = Decimal("0.01")

_TAX = {"España": 21, "Portugal": 23, "Francia": 20, "Italia": 22, "Alemania": 19}


# --- Los perfiles ------------------------------------------------------------------------

_TPV_COLUMNS = {
    "external_line_id": "Id línea", "document_id": "Ticket", "transaction_date": "Fecha",
    "transaction_time": "Hora", "status": "Estado", "product_ref": "Código", "product_name": "Artículo",
    "product_category": "Familia", "product_model": "Modelo", "product_size": "Talla",
    "product_color": "Color", "quantity": "Unidades", "unit_price": "PVP", "discount_amount": "Descuento",
    "discount_reason": "Promoción", "cost_amount": "Coste ud.", "tax_rate": "IVA %",
    "customer_ref": "Tarjeta cliente", "country": "País", "region": "Provincia", "store": "Tienda",
    "channel": "Canal", "seller": "Vendedor", "supplier": "Proveedor", "brand": "Marca",
    "payment_method": "Forma de pago"}

_WEB_COLUMNS = {
    "document_id": "Order", "transaction_date": "Created at", "status": "Status",
    "cancelled_at": "Cancelled at", "currency": "Currency", "customer_ref": "Customer ID",
    "customer_email": "Email", "customer_name": "Customer name", "country": "Country", "region": "Province",
    "payment_method": "Payment method", "discount_reason": "Coupon", "order_discount": "Order discount",
    "order_shipping": "Shipping", "product_ref": "SKU", "product_name": "Product",
    "product_category": "Category", "product_model": "Style", "product_size": "Size",
    "product_color": "Color", "brand": "Brand", "quantity": "Quantity", "unit_price": "Unit price",
    "tax_rate": "Tax rate", "store": "Store", "channel": "Channel"}
# Lo que la web solo escribe en la primera fila de cada pedido.
_WEB_ORDER_FIELDS = ("transaction_date", "status", "cancelled_at", "currency", "customer_ref",
                     "customer_email", "customer_name", "country", "region", "payment_method", "discount_reason",
                     "store", "channel")

_WHOLESALE_COLUMNS = {
    "document_id": "Factura", "transaction_date": "Fecha", "customer_ref": "Cód. cliente",
    "customer_name": "Cliente", "country": "País", "region": "Región", "seller": "Comercial", "product_ref": "Referencia",
    "product_name": "Descripción", "product_category": "Familia", "product_model": "Modelo",
    "product_size": "Talla", "product_color": "Color", "supplier": "Proveedor", "brand": "Marca",
    "quantity": "Cantidad", "unit_price": "Precio neto", "cost_amount": "Coste total",
    "tax_rate": "IVA %", "store": "Tienda", "channel": "Canal", "payment_method": "Forma de pago"}
_WHOLESALE_SHEET = "Facturas"


def profiles() -> dict[str, ImportProfile]:
    """Los tres perfiles, por origen: `tpv`, `online` y `mayorista`."""
    return {
        "tpv": ImportProfile(
            name="TPV de las tiendas", source_system="Exportación CSV del TPV (datos inventados)",
            notes="Un ticket por compra, con IVA incluido. Las devoluciones y los tickets anulados "
                  "vienen en positivo: los distingue su estado.",
            columns=_TPV_COLUMNS, encoding="cp1252", csv_delimiter=";", skip_rows=1, timezone=TIMEZONE,
            date_format="%d/%m/%Y", decimal_separator=",", thousands_separator=".", currency=CURRENCY,
            tax_mode="included", default_tax_rate=Decimal(21), discount_applied=False, cost_basis="unit",
            uppercase_product_ref=True,
            status_values={"Cobrado": "completed", "Devuelto": "returned", "Anulado": "cancelled"},
            classification_rules=(
                Rule(line_type="cancellation", description="Ticket anulado", statuses={"cancelled"},
                     force_sign="negative"),
                Rule(line_type="return", description="Devolución en tienda", statuses={"returned"},
                     force_sign="negative"),
                Rule(line_type="sale", description="Venta", statuses={"completed"},
                     quantity_sign="positive"))),
        "online": ImportProfile(
            name="Tienda online", source_system="Exportación CSV de la web (datos inventados)",
            notes="Una fila por artículo; los datos del pedido, solo en la primera. El cupón y el envío "
                  "son del pedido entero. No trae coste.",
            columns=_WEB_COLUMNS, timezone=TIMEZONE, tax_mode="included", fill_down=_WEB_ORDER_FIELDS,
            status_values={"paid": "completed", "returned": "returned", "pending": "pending",
                           "cancelled": "cancelled"},
            classification_rules=(
                Rule(line_type="other", description="Pedido anulado antes de enviarse: no es una venta",
                     statuses={"cancelled"}),
                Rule(line_type="other", description="Pedido sin pagar: todavía no es una venta",
                     statuses={"pending"}),
                Rule(line_type="return", description="Devolución", statuses={"returned"},
                     quantity_sign="negative"),
                Rule(line_type="sale", description="Venta", statuses={"completed"},
                     quantity_sign="positive"))),
        "mayorista": ImportProfile(
            name="Facturas a mayoristas", source_system="Excel del programa de facturación (datos inventados)",
            notes="Sin IVA y con el descuento ya hecho en el precio. Los abonos empiezan por AB y vienen "
                  "en negativo.",
            columns=_WHOLESALE_COLUMNS, sheet_name=_WHOLESALE_SHEET, skip_rows=2, timezone=TIMEZONE,
            currency=CURRENCY, tax_mode="excluded", cost_basis="line", uppercase_product_ref=True,
            classification_rules=(
                Rule(line_type="shipping", description="Portes", product_refs={"PORTES"}),
                Rule(line_type="return", description="Abono", document_prefix="AB",
                     quantity_sign="negative"),
                Rule(line_type="sale", description="Venta", quantity_sign="positive")))}


STOCK_COLUMNS = {"product_ref": "Código", "product_name": "Nombre", "store": "Tienda",
                 "quantity": "Cantidad", "unit_cost": "Coste por unidad"}


# --- El catálogo -------------------------------------------------------------------------

_SIZES = (("XS", 7), ("S", 21), ("M", 34), ("L", 26), ("XL", 12))
_SHOES = (("37", 12), ("38", 20), ("39", 22), ("40", 16), ("41", 11), ("42", 11), ("43", 8))
_ONE = (("", 1),)
_ATELIER, _PUNTO, _PIEL = "Atelier Duero", "Punto Atlántico", "Curtidos Ría"
_HOUSE, _BASIC, _SHOE = "Lindera", "Lindera Básicos", "Calzados Brezo"


@dataclass(frozen=True)
class _Model:
    code: str
    name: str
    category: str
    price: int                              # Con IVA, en tienda.
    weight: int
    colors: tuple[str, ...] = ("",)
    sizes: tuple = _SIZES
    season: str = "todo"                    # «verano», «invierno» o «todo».
    supplier: str = _ATELIER
    brand: str = _HOUSE
    cost: float = 0.36                      # Del precio sin IVA.
    stopped: int | None = None              # Días antes del final desde los que no se vende.
    returned: float = 1.0                   # Cuánto más que los demás se devuelve en la web.


_MODELS = (
    _Model("CAM-BRI", "Camisa Brisa", "Camisas", 49, 60, ("Blanco", "Azul", "Arena")),
    _Model("CAM-OXF", "Camisa Oxford", "Camisas", 55, 34, ("Blanco", "Celeste")),
    _Model("CAM-LIN", "Camisa Lino", "Camisas", 62, 40, ("Blanco", "Verde"), season="verano"),
    _Model("TOP-BAS", "Camiseta Básica", "Camisetas", 19, 130, ("Blanco", "Negro", "Gris", "Marino"),
           supplier=_PUNTO, brand=_BASIC, cost=0.30),
    _Model("TOP-RAY", "Camiseta Marinera", "Camisetas", 27, 70, ("Marino", "Rojo"), supplier=_PUNTO, cost=0.31),
    _Model("TOP-EST", "Camiseta Edición Faro", "Camisetas", 32, 32, ("Blanco",), supplier=_PUNTO, stopped=95),
    _Model("PAN-CHI", "Pantalón Chino", "Pantalones", 59, 55, ("Beige", "Marino", "Verde")),
    _Model("PAN-VAQ", "Vaquero Recto", "Pantalones", 69, 62, ("Azul", "Negro"), cost=0.40),
    _Model("PAN-COR", "Pantalón Corto", "Pantalones", 39, 36, ("Beige", "Azul"), season="verano"),
    _Model("VES-DUN", "Vestido Duna", "Vestidos", 79, 46, ("Terracota", "Negro"), season="verano", returned=3.4),
    _Model("VES-NOR", "Vestido Norte", "Vestidos", 89, 30, ("Verde", "Burdeos"), season="invierno"),
    _Model("FAL-MID", "Falda Midi", "Vestidos", 52, 24, ("Negro", "Camel")),
    _Model("JER-TRE", "Jersey Trenzado", "Punto", 75, 58, ("Crudo", "Gris", "Burdeos"), season="invierno",
           supplier=_PUNTO, cost=0.42),
    _Model("JER-FIN", "Jersey Fino", "Punto", 55, 40, ("Marino", "Camel"), season="invierno",
           supplier=_PUNTO, cost=0.40),
    _Model("CHA-REB", "Chaqueta de Punto", "Punto", 82, 22, ("Gris",), season="invierno", supplier=_PUNTO,
           cost=0.44, stopped=130),
    _Model("ABR-LAN", "Abrigo de Lana", "Abrigos", 189, 24, ("Camel", "Negro"), season="invierno", cost=0.45),
    _Model("ABR-PLU", "Plumífero Ligero", "Abrigos", 119, 30, ("Negro", "Verde"), season="invierno", cost=0.43),
    _Model("GAB-CLA", "Gabardina Clásica", "Abrigos", 145, 16, ("Beige",), cost=0.41),
    _Model("ZAP-URB", "Zapatilla Urbana", "Calzado", 85, 44, ("Blanco", "Negro"), _SHOES, supplier=_PIEL,
           brand=_SHOE, cost=0.47),
    _Model("BOT-CHE", "Botín Chelsea", "Calzado", 129, 20, ("Negro", "Cuero"), _SHOES, "invierno", _PIEL,
           _SHOE, 0.48),
    _Model("SAN-PIE", "Sandalia de Piel", "Calzado", 65, 22, ("Cuero",), _SHOES, "verano", _PIEL, _SHOE, 0.46),
    _Model("ACC-CIN", "Cinturón de Piel", "Accesorios", 35, 46, sizes=_ONE, supplier=_PIEL, cost=0.33),
    _Model("ACC-KIT", "Kit de Cuidado del Cuero", "Accesorios", 14, 20, sizes=_ONE, supplier=_PIEL, brand=""),
    _Model("ACC-BUF", "Bufanda de Lana", "Accesorios", 29, 34, sizes=_ONE, season="invierno", supplier=_PUNTO),
    _Model("ACC-GOR", "Gorro de Lana", "Accesorios", 19, 22, sizes=_ONE, season="invierno", supplier=_PUNTO),
    _Model("ACC-BOL", "Bolso Tote", "Accesorios", 45, 30, sizes=_ONE, supplier=_PIEL, cost=0.35),
    _Model("ACC-CAL", "Calcetines, Pack de 3", "Accesorios", 12, 60, sizes=_ONE, supplier=_PUNTO, brand=_BASIC),
    _Model("ACC-SOM", "Sombrero de Paja", "Accesorios", 25, 16, sizes=_ONE, season="verano", supplier=""),
)
# Quien lleva lo primero, a menudo lleva lo segundo.
_PAIRS = {"ACC-CIN": ("ACC-KIT", 0.38), "ACC-BUF": ("ACC-GOR", 0.42)}
_COLOR_WEIGHT = (50, 30, 20, 15)
# La web cambió el código de este artículo y durante un tiempo usó los dos.
_OLD_CODE = ("ACC-BOL", "BOLSO-TOTE")


@dataclass(frozen=True)
class _Item:
    ref: str
    model: _Model
    size: str
    color: str
    weight: float

    @property
    def name(self) -> str:
        variant = " ".join(part for part in (self.color, self.size) if part)
        return f"{self.model.name} {variant}".strip()

    @property
    def style(self) -> str:
        return self.model.name if self.size or self.color else ""

    def cost(self) -> Decimal:
        return _cents(Decimal(self.model.price) / Decimal("1.21") * Decimal(str(self.model.cost)))


def _catalog() -> list[_Item]:
    items = []
    for model in _MODELS:
        for color, color_weight in zip(model.colors, _COLOR_WEIGHT):
            total = sum(weight for _, weight in model.sizes)
            for size, size_weight in model.sizes:
                ref = "-".join(part for part in (model.code, color[:3].upper(), size) if part)
                items.append(_Item(ref, model, size, color, color_weight / 100 * size_weight / total))
    return items


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENT, ROUND_HALF_UP)


# --- Dónde, cuándo y quién ---------------------------------------------------------------

@dataclass(frozen=True)
class _Store:
    name: str
    region: str
    sellers: tuple[str, ...]
    daily: float                            # Tickets sin tarjeta en un día normal.
    opened: int = 0                         # Días desde el principio.


_WEB_STORE, _WHOLESALE_STORE = "Tienda online", "Mayorista"
_STORE_HOURS = {10: 4, 11: 8, 12: 11, 13: 9, 14: 4, 16: 4, 17: 8, 18: 12, 19: 14, 20: 9}
_WEB_HOURS = {7: 2, 9: 4, 11: 5, 13: 7, 15: 6, 17: 5, 19: 7, 21: 13, 22: 15, 23: 8}
_WEEKDAY = (0.75, 0.75, 0.8, 0.9, 1.25, 1.9, 0.0)
# Enero y julio son de rebajas; noviembre y diciembre, los mejores meses.
_MONTH = (1.15, 0.75, 0.85, 0.95, 1.0, 1.05, 1.2, 0.7, 0.95, 1.0, 1.25, 1.55)
_WARM = (0.1, 0.15, 0.5, 1.0, 1.8, 2.3, 2.3, 1.6, 0.8, 0.3, 0.1, 0.1)
_COLD = (1.9, 1.6, 1.0, 0.5, 0.2, 0.05, 0.05, 0.15, 0.9, 1.6, 2.2, 2.3)

_WEB_PLACES = ((("España", "Madrid"), 24), (("España", "Barcelona"), 17), (("España", "Valencia"), 9),
               (("España", "Sevilla"), 7), (("España", "Bizkaia"), 6), (("España", "Zaragoza"), 4),
               (("Portugal", "Lisboa"), 8), (("Portugal", "Porto"), 5), (("Francia", "Île-de-France"), 8),
               (("Francia", "Nouvelle-Aquitaine"), 4), (("Italia", "Lombardia"), 5), (("Alemania", "Berlin"), 3))
_WHOLESALE_PLACES = ((("España", "Asturias"), 3), (("España", "Navarra"), 3), (("España", "Galicia"), 3),
                     (("Portugal", "Porto"), 4), (("Francia", "Occitanie"), 4), (("Italia", "Toscana"), 2))
_FIRST_NAMES = ("Alba", "Bruno", "Carla", "Diego", "Elisa", "Félix", "Gala", "Hugo", "Irene", "Joel", "Lara", "Marcos",
                "Nerea", "Óscar", "Paula", "Quim", "Rocío", "Saúl", "Teresa", "Unai", "Vera", "Xavi", "Yaiza")
_SURNAMES = ("Arce", "Bosque", "Calzada", "Duero", "Encina", "Fresno", "Granado", "Hierro", "Islares", "Jara", "Laguna",
             "Montes", "Nogal", "Olmo", "Prado", "Quejigo", "Ribera", "Soto", "Tejo", "Umbría", "Valle", "Yedra",
             "Zarzal", "Álamo", "Brezo", "Cumbre", "Dehesa", "Espino", "Fuentes")
_AGENTS = ("Inés (mayorista)", "Jon (mayorista)")
# Lo que le pasa a algunos mayoristas: compran menos, dejan algunos artículos o se van.
_SHRINKING = {3: 0.40, 8: 0.50}
_DROPPING = {5: 3, 11: 2}
_LOST = {15, 22}


def person_name(number: int) -> str:
    """Un nombre inventado, siempre el mismo para el mismo número."""
    return (f"{_FIRST_NAMES[number % len(_FIRST_NAMES)]} {_SURNAMES[number % len(_SURNAMES)]} "
            f"{_SURNAMES[(number // 7 + 3) % len(_SURNAMES)]}")


def shop_name(number: int) -> str:
    return f"{('Boutique', 'Moda', 'Casa')[number % 3]} {_SURNAMES[number % len(_SURNAMES)]}"


@dataclass(frozen=True)
class Event:
    """Algo que explica un cambio en el gráfico: se guarda como nota."""
    first: date
    last: date
    text: str


@dataclass
class Demo:
    """Todo lo de la demostración, ya calculado; `write` lo pasa a archivos."""
    end: date
    start: date
    events: list[Event]
    tpv: list[tuple[date, list]] = field(default_factory=list)
    online: list[tuple[date, list]] = field(default_factory=list)
    wholesale: list[tuple[date, list]] = field(default_factory=list)
    stock: list[list] = field(default_factory=list)
    new_stock: list[list] = field(default_factory=list)

    @property
    def history_end(self) -> date:
        return self.end - timedelta(days=LIVE_DAYS)


def months_before(day: date, months: int) -> date:
    """El primer día del mes que cae tantos meses antes."""
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, 1)


class _Builder:
    def __init__(self, end: date) -> None:
        self.rng = Random(SEED)
        self.end, self.start = end, months_before(end, MONTHS)
        self.days = (end - self.start).days + 1
        self.items = _catalog()
        self.by_model: dict[str, list[_Item]] = defaultdict(list)
        for item in self.items:
            self.by_model[item.model.code].append(item)
        opened = (months_before(end, 14) - self.start).days
        self.stores = (
            _Store("Lindera Madrid", "Madrid", ("Alba", "Bruno", "Celia"), 9.0),
            _Store("Lindera Valencia", "Valencia", ("Darío", "Elsa"), 6.0),
            _Store("Lindera Barcelona", "Barcelona", ("Fermín", "Gala"), 7.5, opened))
        works = months_before(end, 9) + timedelta(days=10)
        self.closed = (works, works + timedelta(days=11))
        year = end.year if (end.month, end.day) >= (11, 27) else end.year - 1
        self.black = (date(year, 11, 21), date(year, 11, 27))
        self.demo = Demo(end, self.start, [
            Event(self.start + timedelta(days=opened), self.start + timedelta(days=opened),
                  "Abre la tienda de Barcelona"),
            Event(*self.closed, "Obras: la tienda de Valencia está cerrada"),
            Event(*self.black, "Campaña de Black Friday en la web y en las tiendas")])
        self.number = self.line = self.order = 0
        self.sold: dict[str, int] = defaultdict(int)      # Unidades de los últimos días.

    def day(self, offset: int) -> date:
        return self.start + timedelta(days=offset)

    def count(self, day: date, item: _Item, units: int) -> None:
        if (self.end - day).days < _STOCK_DAYS:
            self.sold[item.ref] += units

    def demand(self, day: date) -> float:
        """Cuánto se vende ese día frente a uno normal: temporada, crecimiento y campañas."""
        growth = 1 + 0.13 * (day - self.start).days / 365
        return _MONTH[day.month - 1] * growth * (1.9 if self.is_black(day) else 1)

    @staticmethod
    def is_black(day: date) -> bool:
        return day.month == 11 and 21 <= day.day <= 27

    def pick(self, day: date) -> _Item:
        left = (self.end - day).days
        options = [m for m in _MODELS if m.stopped is None or left >= m.stopped]
        season = {"todo": 1.0, "verano": _WARM[day.month - 1], "invierno": _COLD[day.month - 1]}
        model = self.rng.choices(options, [m.weight * season[m.season] for m in options])[0]
        variants = self.by_model[model.code]
        return self.rng.choices(variants, [v.weight for v in variants])[0]

    def basket(self, day: date, size: int) -> list[_Item]:
        chosen: dict[str, _Item] = {}
        for _ in range(self.rng.choices((1, 2, 3, 4), (46, 32, 15, 7))[0] if size > 1 else 1):
            item = self.pick(day)
            chosen.setdefault(item.ref, item)
        for item in list(chosen.values()):
            other, chance = _PAIRS.get(item.model.code, ("", 0))
            if other and self.rng.random() < chance:
                chosen.setdefault(other, self.by_model[other][0])
        return list(chosen.values())

    def visits(self, count: int, known: int) -> list[tuple[int, list[int]]]:
        """Los días de compra de cada cliente. Los primeros `known` ya lo eran al empezar."""
        found, rng = [], self.rng
        for number in range(1, count + 1):
            first = rng.randrange(45) if number <= known else rng.randrange(45, self.days)
            kind = rng.choices(("fiel", "habitual", "ocasional", "perdido", "una vez"), (8, 24, 28, 12, 28))[0]
            last = self.days
            every = {"fiel": rng.randrange(18, 32), "habitual": rng.randrange(40, 75), "una vez": 9999,
                     "ocasional": rng.randrange(100, 190), "perdido": rng.randrange(18, 40)}[kind]
            if kind == "perdido":
                first = rng.randrange(self.days - 150)
                last = first + rng.randrange(110, 420)
            days, day = [], first
            while day < min(last, self.days):
                # Quien compra a su ritmo no mira el calendario; los demás, sí.
                if kind in ("fiel", "perdido", "una vez") or rng.random() < self.demand(self.day(day)) / 1.7:
                    days.append(day)
                day += max(1, round(every * rng.uniform(0.7, 1.3)))
            found.append((number, days))
        return found

    # --- Tiendas ---

    def build_tpv(self) -> None:
        rng = self.rng
        tickets: list[tuple[date, _Store, str]] = []
        for number, days in self.visits(1700, 420):
            store = rng.choices(self.stores, (45, 28, 27))[0]
            for offset in days:
                if offset < store.opened:
                    continue
                # Alguna vez se teclea la tarjeta en minúsculas o sin el guion.
                code = f"T-{number:04d}"
                if number in (42, 87, 130) and rng.random() < 0.4:
                    code = code.lower()
                tickets.append((self.day(offset), store, code))
        for offset in range(self.days):
            day = self.day(offset)
            for store in self.stores:
                if offset >= store.opened:
                    mean = store.daily * _WEEKDAY[day.weekday()] * self.demand(day)
                    tickets += [(day, store, "")] * max(0, round(rng.gauss(mean, math.sqrt(mean) * 0.8)))
        for day, store, customer in sorted(tickets, key=lambda t: (t[0], t[1].name, t[2])):
            if day.weekday() == 6:          # Los domingos se cierra: la compra es del sábado.
                day -= timedelta(days=1)
            if day < self.start or (store.name == "Lindera Valencia" and self.closed[0] <= day <= self.closed[1]):
                continue
            self.ticket(day, store, customer)

    def ticket(self, day: date, store: _Store, customer: str) -> None:
        rng = self.rng
        self.number += 1
        number, seller = self.number, rng.choice(store.sellers)
        at = datetime.combine(day, time(rng.choices(list(_STORE_HOURS), list(_STORE_HOURS.values()))[0],
                                        rng.randrange(60)))
        payment = rng.choices(("Tarjeta", "Efectivo", "Bizum"), (70, 20, 10))[0]
        cancelled = rng.random() < 0.006
        for item in self.basket(day, 4):
            units = rng.choices((1, 2, 3), (88, 9, 3))[0]
            rate, reason = 0, ""
            if day.month in (1, 7) and rng.random() < 0.55:
                rate, reason = 25, "Rebajas de invierno" if day.month == 1 else "Rebajas de verano"
            elif self.is_black(day) and rng.random() < 0.6:
                rate, reason = 20, "Black Friday"
            elif customer and rng.random() < 0.12:
                rate, reason = 10, "Club Lindera"
            elif rng.random() < 0.015:
                rate = 15                   # Un descuento a mano, sin decir por qué.
            discount = _cents(Decimal(item.model.price * units * rate) / 100)
            self.count(day, item, units)

            def add(ticket: str, when: datetime, status: str) -> None:
                self.line += 1
                self.demo.tpv.append((when.date(), [
                    f"L{self.line:07d}", ticket, when.strftime("%d/%m/%Y"), when.strftime("%H:%M"), status,
                    item.ref, item.name, item.model.category, item.style, item.size, item.color, units,
                    _comma(Decimal(item.model.price)), _comma(discount) if rate else "", reason,
                    _comma(item.cost()), 21, customer, "España", store.region, store.name, "Tienda física",
                    seller, item.model.supplier, item.model.brand, payment]))

            add(f"{number:06d}", at, "Cobrado")
            if cancelled:
                add(f"AN{number:06d}", at + timedelta(minutes=4), "Anulado")
            elif rng.random() < 0.028:
                back = at + timedelta(days=rng.randrange(2, 21))
                back -= timedelta(days=back.weekday() == 6)
                if back.date() <= self.end:
                    add(f"DV{number:06d}", back, "Devuelto")

    # --- Web ---

    def build_online(self) -> None:
        rng, zone = self.rng, ZoneInfo(TIMEZONE)
        orders = []
        for number, days in self.visits(3100, 500):
            place = rng.choices([p for p, _ in _WEB_PLACES], [w for _, w in _WEB_PLACES])[0]
            # Cinco personas se registraron dos veces con el mismo correo.
            mail = number - 2000 if 2101 <= number <= 2105 else number
            orders += [(self.day(offset), number, mail, place, position)
                       for position, offset in enumerate(days)]
        for day, number, mail, (country, region), position in sorted(orders):
            self.order += 1
            at = datetime.combine(day, time(rng.choices(list(_WEB_HOURS), list(_WEB_HOURS.values()))[0],
                                            rng.randrange(60), rng.randrange(60)), zone)
            basket = [(item, rng.choices((1, 2), (90, 10))[0]) for item in self.basket(day, 4)]
            total = sum(item.model.price * units for item, units in basket)
            coupon, rate = "", 0
            if self.is_black(day) and rng.random() < 0.7:
                coupon, rate = "BLACKWEEK", 20
            elif position == 0 and rng.random() < 0.35:
                coupon, rate = "BIENVENIDA10", 10
            elif position and rng.random() < 0.10:
                coupon, rate = "VUELVE15", 15
            elif total < 60 and rng.random() < 0.12:
                coupon = "ENVIOGRATIS"
            shipping = "0.00" if total >= 60 or coupon == "ENVIOGRATIS" else "4.95"
            status = "paid"
            if rng.random() < 0.012:
                status = "cancelled"
            elif (self.end - day).days < 4 and rng.random() < 0.06:
                status = "pending"
            head = {"status": status, "currency": CURRENCY, "customer_ref": f"W-{number:05d}",
                    "customer_email": f"cliente{mail:05d}@example.com", "customer_name": person_name(mail),
                    "country": country, "region": region,
                    "payment_method": rng.choices(("Card", "PayPal", "Klarna"), (64, 26, 10))[0],
                    "store": _WEB_STORE, "channel": "Online"}
            sent = {"discount_reason": coupon, "order_shipping": shipping,
                    "order_discount": str(_cents(Decimal(total * rate) / 100)) if rate else ""}
            if status == "cancelled":
                sent["cancelled_at"] = (at + timedelta(hours=2)).isoformat()
            self.web_rows(f"#{10000 + self.order}", at, head | sent, basket, country)
            if status != "paid":
                continue
            back = [(item, -units) for item, units in basket if rng.random() < 0.085 * item.model.returned]
            when = at + timedelta(days=rng.randrange(5, 24))
            if back and when.date() <= self.end:
                self.web_rows(f"#R{10000 + self.order}", when, head | {"status": "returned"}, back, country)

    def web_rows(self, order: str, at: datetime, head: dict, basket, country: str) -> None:
        for position, (item, units) in enumerate(basket):
            self.count(at.date(), item, units)
            ref = item.ref
            if ref == _OLD_CODE[0] and at.date() < months_before(self.end, 7):
                ref = _OLD_CODE[1]
            row = {"document_id": order, "product_ref": ref, "product_name": item.name,
                   "product_category": item.model.category, "product_model": item.style,
                   "product_size": item.size, "product_color": item.color, "brand": item.model.brand,
                   "quantity": units, "unit_price": f"{item.model.price}.00", "tax_rate": _TAX[country]}
            if position == 0:
                row |= head | {"transaction_date": at.isoformat()}
            self.demo.online.append((at.date(), [row.get(name, "") for name in _WEB_COLUMNS]))

    # --- Mayorista ---

    def build_wholesale(self) -> None:
        rng = self.rng
        invoices = []
        sold = [item for item in self.items if item.model.stopped is None]
        for number in range(1, 35):
            place = rng.choices([p for p, _ in _WHOLESALE_PLACES], [w for _, w in _WHOLESALE_PLACES])[0]
            # Cada uno repite casi siempre lo mismo: por eso se nota lo que deja de pedir.
            usual = rng.sample(sold, rng.randrange(7, 13))
            every, size = rng.randrange(16, 30), rng.randrange(3, 11)
            day = rng.randrange(25) if number <= 24 else rng.randrange(60, 500)
            while day < self.days:
                left = self.days - 1 - day
                if number in _LOST and left < 125:
                    break
                kept = usual[_DROPPING.get(number, 0):] if left < 115 else usual
                scale = _SHRINKING.get(number, 1) if left < 100 else 1
                invoices.append((self.day(day), number, place, [
                    (item, max(1, round(size * scale * rng.uniform(0.7, 1.4))))
                    for item in kept if rng.random() < 0.85]))
                day += max(5, round(every * rng.uniform(0.8, 1.2)))
        for count, (day, number, place, basket) in enumerate(sorted(invoices, key=lambda i: i[:2]), start=1):
            if day.weekday() > 4:
                day -= timedelta(days=day.weekday() - 4)
            if day < self.start or not basket:
                continue
            self.invoice(f"FM{count:05d}", day, number, place, basket)
            if rng.random() < 0.05 and day + timedelta(days=12) <= self.end:
                item, units = rng.choice(basket)
                self.invoice(f"AB{count:05d}", day + timedelta(days=12), number, place,
                             [(item, -max(1, units // 2))], shipping=False)
        self.faulty_order()

    def faulty_order(self) -> None:
        """Un pedido grande de abrigos que se devuelve casi entero en el último mes completo: con
        él, las devoluciones de ese mes son más del doble de las habituales y salta un aviso."""
        after = self.demo.history_end + timedelta(days=1)
        month = months_before(after, 1)
        place = ("Francia", "Occitanie")
        coats = self.by_model["ABR-LAN"]
        self.invoice("FM90001", month - timedelta(days=9), 35, place, [(item, 22) for item in coats])
        self.invoice("AB90001", month + timedelta(days=13), 35, place, [(item, -20) for item in coats],
                     shipping=False)

    def invoice(self, document: str, day: date, number: int, place, basket, shipping: bool = True) -> None:
        country, region = place
        common = [_AGENTS[number % 2]]
        tax = 21 if country == "España" else 0      # Entre empresas de la UE, sin IVA.
        tail = [tax, _WHOLESALE_STORE, "Mayorista", "Transferencia"]
        start = [document, day, f"M-{number:03d}", shop_name(number), country, region, *common]
        for item, units in basket:
            self.count(day, item, units)
            price = _cents(Decimal(item.model.price) / Decimal("1.21") * Decimal("0.62"))
            self.demo.wholesale.append((day, [
                *start, item.ref, item.name, item.model.category, item.style, item.size, item.color,
                item.model.supplier, item.model.brand, units, price, item.cost() * units, *tail]))
        if shipping:
            self.demo.wholesale.append((day, [
                *start, "PORTES", "Portes", "", "", "", "", "", "", 1, Decimal("12.00"), None, *tail]))

    # --- Existencias ---

    def build_stock(self) -> None:
        places = [store.name for store in self.stores] + [_WEB_STORE]
        for item in self.items:
            # De lo que se vende hay entre tres semanas y tres meses; de lo que ya no, lo que sobró.
            days = self.rng.uniform(20, 90)
            units = max(8, round(self.sold[item.ref] / _STOCK_DAYS * days))
            if item.model.stopped:
                units = self.rng.randrange(16, 56)
            elif item.size == "M" and item.model.code in ("TOP-BAS", "JER-TRE"):
                units = 0 if item.color == item.model.colors[0] else 4      # Las tallas agotadas.
            for position, name in enumerate(places):
                here = units // 4 + (position < units % 4)
                row = [item.ref, item.name, name, here, _comma(item.cost())]
                self.demo.stock.append(row)
                # Una semana después: se ha vendido algo y han repuesto lo que se acababa.
                later = 40 if units <= 4 else max(0, here - self.rng.randrange(0, 3))
                self.demo.new_stock.append([*row[:3], later, row[4]])


def build(end: date) -> Demo:
    """Las ventas y existencias de los 30 meses que acaban en `end`."""
    builder = _Builder(end)
    builder.build_tpv()
    builder.build_online()
    builder.build_wholesale()
    builder.build_stock()
    demo = builder.demo
    # Por días. La web y el mayorista ya van pedido a pedido, y sus filas no se pueden separar.
    for rows in (demo.tpv, demo.online, demo.wholesale):
        rows.sort(key=lambda row: row[0])
    return demo


# --- Los archivos ------------------------------------------------------------------------

@dataclass(frozen=True)
class DemoFile:
    path: Path
    profile: str | None         # La clave de su perfil; None, el de existencias.
    live: bool                  # Para importarlo delante del público.


def write(demo: Demo, folder: Path) -> list[DemoFile]:
    """Escribe todos los archivos en la carpeta, y los perfiles en JSON."""
    folder.mkdir(parents=True, exist_ok=True)
    cut = demo.history_end

    def split(rows, live: bool) -> list[list]:
        return [row for day, row in rows if (day > cut) == live]

    files = []
    for live, prefix in ((False, "1-historico"), (True, "2-esta-semana")):
        for key, name, content in (
                ("tpv", "tpv-tiendas.csv", _tpv(split(demo.tpv, live), cut if not live else demo.end)),
                ("online", "tienda-online.csv", _csv(_WEB_COLUMNS.values(), split(demo.online, live)).encode()),
                ("mayorista", "facturas-mayoristas.xlsx", _xlsx(split(demo.wholesale, live))),
                (None, "existencias.csv", _csv(STOCK_COLUMNS.values(), demo.new_stock if live else demo.stock,
                                               ";").encode())):
            path = folder / f"{prefix}-{name}"
            path.write_bytes(content)
            files.append(DemoFile(path, key, live))
    path = folder / "3-tpv-con-errores.csv"
    path.write_bytes(_tpv(_broken(demo), demo.end))
    files.append(DemoFile(path, "tpv", True))
    for key, profile in profiles().items():
        (folder / f"perfil-{key}.json").write_text(
            profile.model_dump_json(indent=2, exclude_defaults=True) + "\n", encoding="utf-8")
    return files


def _broken(demo: Demo) -> list[list]:
    """Diez ventas sueltas del último día, con cuatro fallos de los que da un archivo de verdad."""
    names = list(_TPV_COLUMNS)
    rows = [list(row) for _, row in demo.tpv if row[names.index("status")] == "Cobrado"][-10:]
    for number, row in enumerate(rows, start=1):
        row[names.index("external_line_id")] = f"E{number:07d}"
        row[names.index("document_id")] = f"E{number:05d}"
    rows[1][names.index("transaction_date")] = f"31/02/{demo.end.year}"
    rows[3][names.index("unit_price")] = "consultar"
    rows[5][names.index("status")] = "En depósito"
    rows[7][names.index("quantity")] = "dos"
    return [*rows, list(rows[8])]           # Y una fila repetida.


def _comma(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",")


def _csv(header, rows, delimiter: str = ",") -> str:
    output = io.StringIO()
    writer = csv.writer(output, delimiter=delimiter, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue()


def _tpv(rows, end: date) -> bytes:
    title = f"Listado de ventas de las tiendas hasta el {end:%d/%m/%Y}\r\n"
    return (title + _csv(_TPV_COLUMNS.values(), rows, ";")).encode("cp1252")


def _xlsx(rows) -> bytes:
    book = Workbook(write_only=True)
    sheet = book.create_sheet(_WHOLESALE_SHEET)
    sheet.append(["Lindera Moda · Facturas a mayoristas"])
    sheet.append([])
    sheet.append(list(_WHOLESALE_COLUMNS.values()))
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()
