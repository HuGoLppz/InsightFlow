"""Las ventas inventadas de la empresa de ejemplo (D92).

Escribe un CSV que pasa por la importación de siempre, con su perfil. La semilla es fija: el
mismo último día da siempre el mismo archivo. Productos y clientes son inventados; los clientes
y vendedores son códigos, sin nombres ni correos.

Está hecho para que todos los análisis tengan algo que enseñar: unos pocos productos sostienen
las ventas (D82), tres se dejan de vender (D83), dos parejas se compran juntas (D84), hay
clientes que se pierden (D76) y cada mes llegan bastantes clientes nuevos (D85).
"""

from __future__ import annotations

import calendar
import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from random import Random

from app.services.imports.profile import ClassificationRule, ImportProfile

SEED = 92
MONTHS = 14
CURRENCY = "EUR"

_COLUMNS = ("Pedido", "Fecha", "Código", "Producto", "Categoría", "Cantidad", "Precio",
            "Descuento", "Coste", "Moneda", "Cliente", "País", "Región", "Tienda", "Canal",
            "Vendedor", "Proveedor", "Marca", "Forma de pago", "IVA %", "Promoción", "Modelo", "Talla",
            "Color")


def profile(timezone: str) -> ImportProfile:
    """El perfil con el que se importa el archivo, en la zona horaria de la empresa."""
    return ImportProfile(
        name="Ventas de ejemplo", source_system="Datos inventados por InsightFlow",
        notes="Las ventas de la empresa de ejemplo. No son de nadie.",
        columns={"document_id": "Pedido", "transaction_date": "Fecha", "product_ref": "Código",
                 "product_name": "Producto", "product_category": "Categoría",
                 "quantity": "Cantidad", "unit_price": "Precio", "discount_amount": "Descuento",
                 "cost_amount": "Coste", "currency": "Moneda", "customer_ref": "Cliente",
                 "country": "País", "region": "Región", "store": "Tienda", "channel": "Canal",
                 "seller": "Vendedor", "supplier": "Proveedor", "brand": "Marca",
                 "payment_method": "Forma de pago", "tax_rate": "IVA %",
                 "discount_reason": "Promoción", "product_model": "Modelo", "product_size": "Talla",
                 "product_color": "Color"},
        timezone=timezone, date_format="%Y-%m-%d %H:%M", tax_mode="excluded",
        discount_applied=False, cost_basis="line",
        classification_rules=(
            ClassificationRule(line_type="cancellation", description="Anulación",
                               document_prefix="AN", quantity_sign="negative"),
            ClassificationRule(line_type="return", description="Devolución",
                               quantity_sign="negative"),
            ClassificationRule(line_type="sale", description="Venta", quantity_sign="positive")))


@dataclass(frozen=True)
class _Product:
    ref: str
    name: str
    category: str
    price: str
    weight: int                     # Cuánto se vende respecto a los demás.
    cost_ratio: str | None = "0.55"  # None: el archivo no trae su coste.
    stopped: int | None = None      # Días antes del final desde los que no se vende.


_PRODUCTS = (
    _Product("CAF-01", "Café en grano Colina 1 kg", "Café", "18.90", 90, "0.52"),
    _Product("CAF-02", "Café molido Colina 250 g", "Café", "6.50", 70, "0.50"),
    _Product("CAF-03", "Cápsulas Amanecer, 20 unidades", "Café", "7.90", 60, "0.48"),
    _Product("MAQ-01", "Cafetera espresso Faro", "Cafeteras", "149.00", 16, "0.62"),
    _Product("MAQ-02", "Cafetera de émbolo Brisa", "Cafeteras", "24.90", 14),
    _Product("MAQ-03", "Molinillo manual Roble", "Cafeteras", "39.00", 9),
    _Product("ACC-01", "Filtros de papel, 100 unidades", "Accesorios", "3.95", 18, "0.40"),
    _Product("ACC-02", "Báscula de cocina Nube", "Accesorios", "22.00", 4),
    _Product("ACC-03", "Jarra de leche de acero", "Accesorios", "14.50", 5),
    _Product("ACC-04", "Cepillo de limpieza", "Accesorios", "5.20", 3, None),
    _Product("ACC-05", "Descalcificador 500 ml", "Accesorios", "8.40", 4),
    _Product("TE-01", "Té verde Sencha 100 g", "Té e infusiones", "8.90", 30, "0.45"),
    _Product("TE-02", "Té negro de desayuno 100 g", "Té e infusiones", "7.90", 20, "0.45"),
    _Product("TE-03", "Infusión de manzanilla", "Té e infusiones", "4.60", 12, "0.45"),
    _Product("TE-04", "Rooibos con vainilla", "Té e infusiones", "6.80", 8, "0.45"),
    _Product("TE-05", "Menta poleo ecológica", "Té e infusiones", "4.20", 6, "0.45"),
    _Product("MEN-01", "Tetera de cristal Lago", "Menaje", "26.00", 7),
    _Product("MEN-02", "Taza de gres Arena", "Menaje", "9.50", 22),
    _Product("MEN-03", "Juego de dos vasos térmicos", "Menaje", "17.00", 8),
    _Product("MEN-04", "Termo de viaje 500 ml", "Menaje", "19.90", 10),
    _Product("MEN-05", "Lata para guardar café", "Menaje", "11.00", 6),
    _Product("MEN-06", "Bandeja de bambú", "Menaje", "21.00", 3, None),
    _Product("DUL-01", "Galletas de mantequilla 200 g", "Dulces", "4.90", 24, "0.58"),
    _Product("DUL-02", "Chocolate negro 70 %", "Dulces", "3.60", 28, "0.60"),
    _Product("DUL-03", "Bizcochos de almendra", "Dulces", "5.80", 11, None),
    _Product("DUL-04", "Miel de azahar 500 g", "Dulces", "7.40", 9, None),
    _Product("REG-01", "Caja regalo Amanecer", "Regalos", "34.00", 8, "0.55"),
    _Product("REG-02", "Tarjeta regalo de cerámica", "Regalos", "12.00", 3, None),
    _Product("TEM-01", "Café de cosecha limitada 250 g", "Café", "12.50", 22, "0.50", 70),
    _Product("TEM-02", "Taza edición de invierno", "Menaje", "11.90", 16, "0.55", 100),
    _Product("TEM-03", "Turrón de café artesano", "Dulces", "8.20", 14, "0.60", 135),
)
# De quién se compra cada familia, su marca y si lleva el impuesto reducido (D101 y D105).
_FAMILIES = {"Café": ("Tostadores del Sur", "Colina", True),
             "Té e infusiones": ("Hojas del Mundo", "Lago", True),
             "Dulces": ("Obrador Azahar", "Azahar", True),
             "Cafeteras": ("Suministros Faro", "Faro", False),
             "Accesorios": ("Suministros Faro", "", False),       # Sin marca.
             "Menaje": ("Cerámicas Arena", "Arena", False),
             "Regalos": ("", "", False)}                          # Sin proveedor.
# Impuesto general y reducido de cada país: porcentajes de ejemplo, no una guía fiscal.
_TAX_RATES = {"España": ("21", "10"), "Francia": ("20", "5.5"), "Portugal": ("23", "13"),
              "Alemania": ("19", "7")}
_BY_REF = {p.ref: p for p in _PRODUCTS}
# Parejas que se compran juntas (D84): quien lleva el primero, a menudo lleva el segundo.
_PAIRS = {"CAF-01": ("ACC-01", 0.35), "TE-01": ("MEN-01", 0.30)}

# Los que se venden en varias tallas o colores (D124), y cuánto se vende cada uno: (talla, color, peso).
_VARIANTS = {
    "MEN-02": ("Taza Arena", (("250 ml", "Arena", 40), ("250 ml", "Verde", 24), ("350 ml", "Arena", 22),
                              ("350 ml", "Verde", 10), ("350 ml", "Azul", 4))),
    "MEN-04": ("Termo de viaje", (("500 ml", "Negro", 60), ("500 ml", "Blanco", 30),
                                  ("500 ml", "Rojo", 10)))}
# Por qué se descuenta (D123), y cuánto se usa cada una; lo que no la dice, sin motivo.
_REASONS = (("BIENVENIDA10", 45), ("Rebajas", 30), ("CLUBCAFE", 15), ("", 10))

# País, región y cuántos clientes de la venta online viven allí.
_PLACES = (("España", "Comunidad de Madrid", 30), ("España", "Cataluña", 18),
           ("España", "Andalucía", 12), ("España", "Comunidad Valenciana", 9),
           ("Francia", "Isla de Francia", 9), ("Francia", "Occitania", 5),
           ("Portugal", "Lisboa", 7), ("Portugal", "Norte", 3),
           ("Alemania", "Baviera", 4), ("Alemania", "Berlín", 3))

_STORES = (("Tienda Centro", "España", "Comunidad de Madrid", ("V-01", "V-02", "V-03")),
           ("Tienda Norte", "España", "Cataluña", ("V-04", "V-05")))
_ONLINE = "Tienda online"

# Horas y su peso: en la tienda, el mediodía y la tarde; en la web, la noche.
_STORE_HOURS = {10: 4, 11: 9, 12: 11, 13: 9, 14: 3, 17: 6, 18: 11, 19: 13, 20: 6}
_ONLINE_HOURS = {8: 2, 10: 3, 12: 5, 13: 7, 15: 4, 17: 4, 19: 5, 21: 11, 22: 12, 23: 6}
_STORE_WEEKDAYS = (0.8, 0.8, 0.9, 1.0, 1.3, 1.8, 0.0)      # De lunes a domingo (cerrada).


@dataclass(frozen=True)
class _Customer:
    code: str
    place: tuple[str, str]
    store: int | None           # None: compra en la web.
    first: int                  # Día (desde el principio) de su primera compra.
    last: int                   # Día a partir del cual ya no vuelve.
    every: int                  # Días habituales entre compras.
    size: int                   # Productos distintos por pedido, como mucho.


def first_day(end: date) -> date:
    """El día siguiente al que cae MONTHS meses antes del último."""
    months = end.year * 12 + end.month - 1 - MONTHS
    year, month = divmod(months, 12)
    day = min(end.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day) + timedelta(days=1)


def _customers(rng: Random, days: int) -> list[_Customer]:
    customers = []

    def add(number: int, first: int, last: int, every: int, size: int) -> None:
        country, region, _ = rng.choices(_PLACES, weights=[p[2] for p in _PLACES])[0]
        store = None
        if rng.random() < 0.55:
            store = rng.randrange(len(_STORES))
            country, region = _STORES[store][1:3]
        customers.append(_Customer(f"C-{number:04d}", (country, region), store, first, last,
                                   every, size))

    for number in range(1, 431):
        # Los 70 primeros ya eran clientes; el resto llega a un ritmo de unos 25 al mes.
        first = rng.randrange(30) if number <= 70 else rng.randrange(30, days)
        kind = rng.choices(("fiel", "habitual", "ocasional", "perdido", "una vez"),
                           weights=(6, 22, 30, 16, 26))[0]
        if number <= 12:
            add(number, rng.randrange(20), days, rng.randrange(8, 15), 4)
        elif kind == "fiel":
            add(number, first, days, rng.randrange(14, 25), 4)
        elif kind == "habitual":
            add(number, first, days, rng.randrange(30, 55), 3)
        elif kind == "ocasional":
            add(number, first, days, rng.randrange(75, 150), 2)
        elif kind == "perdido":
            # Compraba a menudo y un día dejó de venir.
            first = rng.randrange(days // 2)
            add(number, first, first + rng.randrange(70, 150), rng.randrange(14, 30), 3)
        else:
            add(number, first, first, 1, 2)
    return customers


def _variant_ref(ref: str, number: int) -> str:
    return f"{ref}-{number}"


def _basket(rng: Random, size: int, days_left: int) -> list[_Product]:
    on_sale = [p for p in _PRODUCTS if p.stopped is None or days_left >= p.stopped]
    chosen: list[_Product] = []
    for _ in range(rng.randrange(1, size + 1)):
        product = rng.choices(on_sale, weights=[p.weight for p in on_sale])[0]
        if product not in chosen:
            chosen.append(product)
    for product in list(chosen):
        companion, chance = _PAIRS.get(product.ref, (None, 0))
        if companion and _BY_REF[companion] not in chosen and rng.random() < chance:
            chosen.append(_BY_REF[companion])
    return chosen


def build_csv(end: date) -> str:
    """El archivo con las ventas de los 14 meses que acaban en `end`."""
    rng = Random(SEED)
    # Aparte: así lo demás sale igual que antes de tener forma de pago.
    payments = Random(SEED + 1)
    extras = Random(SEED + 2)
    start = first_day(end)
    days = (end - start).days + 1
    # Cada pedido: (día, cliente o None, tienda o None, lugar, productos distintos como mucho).
    orders: list[tuple[int, str, int | None, tuple[str, str], int]] = []
    for customer in _customers(rng, days):
        day = customer.first
        while day < days and day <= customer.last:
            orders.append((day, customer.code, customer.store, customer.place, customer.size))
            day += max(1, round(customer.every * (0.6 + rng.random() * 0.8)))
    for day in range(days):         # Ventas en tienda sin identificar al cliente.
        weekday = (start + timedelta(days=day)).weekday()
        for store, (_, country, region, _) in enumerate(_STORES):
            for _ in range(round(_STORE_WEEKDAYS[weekday] * rng.random() * 2.2)):
                orders.append((day, "", store, (country, region), 2))

    lines: list[tuple[datetime, int, list]] = []
    for number, (day, customer, store, place, size) in enumerate(sorted(
            orders, key=lambda order: (order[0], order[1], order[2] or 0)), start=1):
        when = start + timedelta(days=day)
        if store is not None and when.weekday() == 6:       # La tienda cierra los domingos.
            when -= timedelta(days=1)
            if when < start:
                when += timedelta(days=2)
        hours = _ONLINE_HOURS if store is None else _STORE_HOURS
        hour = rng.choices(list(hours), weights=list(hours.values()))[0]
        moment = datetime.combine(when, time(hour, rng.randrange(60)))
        if store is None:
            origin = [_ONLINE, "Online", ""]
        else:
            origin = [_STORES[store][0], "Tienda física", rng.choice(_STORES[store][3])]
            payment = payments.choices(("Tarjeta", "Efectivo", "Bizum"), weights=(62, 28, 10))[0]
        if store is None:
            payment = payments.choices(("Tarjeta", "PayPal", "Transferencia", ""),
                                       weights=(66, 24, 7, 3))[0]
        basket = _basket(rng, size, (end - when).days)
        cancelled = rng.random() < 0.01
        for product in basket:
            quantity = rng.choices((1, 2, 3), weights=(78, 17, 5))[0]
            if Decimal(product.price) > 20:         # De lo caro, uno.
                quantity = 1
            price = Decimal(product.price)
            discount = ((price * quantity / 10).quantize(Decimal("0.01"))
                        if rng.random() < 0.08 else None)
            cost = None
            if product.cost_ratio and rng.random() > 0.04:
                cost = (price * quantity * Decimal(product.cost_ratio)).quantize(Decimal("0.01"))

            supplier, brand, reduced = _FAMILIES[product.category]
            reason = "" if discount is None else extras.choices(
                [r for r, _ in _REASONS], weights=[w for _, w in _REASONS])[0]
            ref, variant = product.ref, ("", "", "")
            if ref in _VARIANTS:
                model, options = _VARIANTS[ref]
                chosen = extras.choices(range(len(options)), weights=[o[2] for o in options])[0]
                ref, variant = _variant_ref(ref, chosen + 1), (model, *options[chosen][:2])
            product_data = [supplier, brand, payment, _TAX_RATES[place[0]][reduced], reason, *variant]

            def line(document: str, at: datetime, sign: int) -> tuple:
                return (at, len(lines), [
                    document, at.strftime("%Y-%m-%d %H:%M"), ref, product.name,
                    product.category, sign * quantity, price,
                    "" if discount is None else discount, "" if cost is None else cost,
                    CURRENCY, customer, *place, *origin, *product_data])

            lines.append(line(f"P-{number:05d}", moment, 1))
            if cancelled:
                lines.append(line(f"AN-{number:05d}", moment + timedelta(minutes=10), -1))
            elif rng.random() < 0.025:
                later = moment + timedelta(days=rng.randrange(2, 15))
                if later.date() <= end:
                    lines.append(line(f"DV-{number:05d}", later, -1))

    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(_COLUMNS)
    writer.writerows(row for _, _, row in sorted(lines, key=lambda item: item[:2]))
    return output.getvalue()


# Existencias (D102): de estos quedan pocas unidades; de este, menos de cero (un recuento mal hecho),
# y este no está en la lista aunque se vende.
_LOW_STOCK = {"CAF-01": 9, "CAF-02": 6}
_NEGATIVE_STOCK = {"ACC-04": -2}
_NOT_LISTED = "DUL-02"
STOCK_COLUMNS = {"product_ref": "Código", "product_name": "Nombre", "quantity": "Cantidad",
                 "unit_cost": "Coste por unidad"}


def build_stock_csv() -> str:
    """Las existencias de la empresa de ejemplo. Uno de cada cuatro productos va sin coste,
    para que se vea el que se toma de las ventas."""
    rng = Random(SEED)
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow(STOCK_COLUMNS.values())
    for position, product in enumerate(_PRODUCTS):
        if product.ref == _NOT_LISTED:
            continue
        quantity = (_LOW_STOCK | _NEGATIVE_STOCK).get(product.ref, rng.randrange(20, 120))
        cost = ""
        if product.cost_ratio and position % 4:
            unit = (Decimal(product.price) * Decimal(product.cost_ratio)).quantize(Decimal("0.01"))
            cost = str(unit).replace(".", ",")
        if product.ref in _VARIANTS:            # Una fila por talla y color; de la última, ninguna.
            count = len(_VARIANTS[product.ref][1])
            for number in range(1, count + 1):
                writer.writerow((_variant_ref(product.ref, number), product.name,
                                 0 if number == count else quantity // number, cost))
            continue
        writer.writerow((product.ref, product.name, quantity, cost))
    return output.getvalue()
