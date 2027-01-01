"""Pedidos de WooCommerce, con su API REST v3 y una clave de solo lectura.

https://woocommerce.github.io/woocommerce-rest-api-docs/#orders. Hecho con la documentación: no se
ha probado con una tienda real.
"""

from __future__ import annotations

import base64
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from app.services.shops import http
from app.services.shops.http import Problem, ShopError
from app.services.shops.rows import (FEE_REF, SHIPPING_REF, STATUSES, Order, number, without_tax)

PAGE = 100
MAX_SAME_SECOND = 50        # Páginas con pedidos cambiados en el mismo segundo.

# WooCommerce guarda la provincia con un código; en España, el de las matrículas antiguas.
PROVINCES = {
    "C": "A Coruña", "VI": "Álava", "AB": "Albacete", "A": "Alicante", "AL": "Almería", "O": "Asturias",
    "AV": "Ávila", "BA": "Badajoz", "PM": "Baleares", "B": "Barcelona", "BU": "Burgos", "CC": "Cáceres",
    "CA": "Cádiz", "S": "Cantabria", "CS": "Castellón", "CE": "Ceuta", "CR": "Ciudad Real", "CO": "Córdoba",
    "CU": "Cuenca", "GI": "Girona", "GR": "Granada", "GU": "Guadalajara", "SS": "Gipuzkoa", "H": "Huelva",
    "HU": "Huesca", "J": "Jaén", "LO": "La Rioja", "GC": "Las Palmas", "LE": "León", "L": "Lleida",
    "LU": "Lugo", "M": "Madrid", "MA": "Málaga", "ML": "Melilla", "MU": "Murcia", "NA": "Navarra",
    "OR": "Ourense", "P": "Palencia", "PO": "Pontevedra", "SA": "Salamanca",
    "TF": "Santa Cruz de Tenerife", "SG": "Segovia", "SE": "Sevilla", "SO": "Soria", "T": "Tarragona",
    "TE": "Teruel", "TO": "Toledo", "V": "Valencia", "VA": "Valladolid", "BI": "Bizkaia", "ZA": "Zamora",
    "Z": "Zaragoza"}


class WooCommerce:
    def __init__(self, address: str, credentials: dict[str, str]) -> None:
        pair = f"{credentials['key']}:{credentials['secret']}".encode()
        self.address = address
        self.headers = {"Authorization": "Basic " + base64.b64encode(pair).decode()}

    def check(self) -> None:
        """Que la dirección y la clave valen para ver pedidos."""
        self._get("orders", per_page=1)

    def orders(self, *, since: date, after: datetime | None) -> Iterator[Order]:
        """Los pedidos hechos desde `since` y cambiados desde `after`, el menos reciente primero.

        Cada tanda empieza donde acabó la anterior, y no en la página siguiente: si un pedido
        cambia entretanto, se va al final en vez de correr a los demás y que se salte alguno."""
        edge = after or datetime(2000, 1, 1, tzinfo=timezone.utc)
        page = 1
        while True:
            found = self._get(
                "orders", per_page=PAGE, page=page, orderby="modified", order="asc", status="any",
                after=f"{since.isoformat()}T00:00:00", dates_are_gmt="true",
                modified_after=f"{edge:%Y-%m-%dT%H:%M:%S}")
            if not isinstance(found, list):
                raise ShopError(Problem.UNEXPECTED)
            read = [self._order(raw) for raw in found]
            yield from read
            if len(found) < PAGE:
                return
            reached = read[-1].modified - timedelta(seconds=1)
            if reached > edge:
                edge, page = reached, 1
            else:
                page += 1
                if page > MAX_SAME_SECOND:      # La tienda no hace caso del filtro: no acabaría nunca.
                    raise ShopError(Problem.UNEXPECTED)

    def _get(self, path: str, **params: Any) -> Any:
        return http.send(self.address, f"/wp-json/wc/v3/{path}?{urlencode(params)}", headers=self.headers).body

    def _order(self, raw: dict) -> Order:
        try:
            refunds = self._get(f"orders/{int(raw['id'])}/refunds", per_page=PAGE) if raw.get("refunds") else []
            return read_order(raw, refunds)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            raise ShopError(Problem.UNEXPECTED) from None


def read_order(raw: dict, refunds: list[dict]) -> Order:
    billing = raw.get("billing") or {}
    place = raw.get("shipping") or {}
    place = place if place.get("country") else billing
    country, state = place.get("country") or None, place.get("state") or None
    email = (billing.get("email") or "").strip().lower() or None
    status = raw["status"] if raw["status"] in STATUSES else (
        "completed" if raw.get("date_paid_gmt") or raw.get("date_paid") else "pending")
    order = Order(str(raw["id"]), _moment(raw["date_modified_gmt"]), {
        "document_id": str(raw.get("number") or raw["id"]), "transaction_date": _moment(raw["date_created_gmt"]),
        "status": status, "currency": raw["currency"],
        "customer_ref": email or (f"ID-{raw['customer_id']}" if raw.get("customer_id") else None),
        "customer_email": email,
        "customer_name": " ".join(p.strip() for p in (billing.get("first_name"), billing.get("last_name")) if p
                                  and p.strip()) or billing.get("company") or None,
        "country": country, "region": PROVINCES.get(state, state) if country == "ES" else state,
        "channel": "WooCommerce", "payment_method": raw.get("payment_method_title") or None,
        "discount_reason": ", ".join(c["code"] for c in raw.get("coupon_lines") or []) or None})
    for line in raw.get("line_items") or []:
        total, before = number(line.get("total")), number(line.get("subtotal"))
        order.add(line["id"], total, number(line.get("total_tax")), quantity=number(line["quantity"]),
                  discount_amount=max(before - total, Decimal(0)), **_product(line))
    for line in raw.get("shipping_lines") or []:
        order.add(line["id"], number(line.get("total")), number(line.get("total_tax")),
                  product_ref=SHIPPING_REF, product_name=line.get("method_title"))
    for line in raw.get("fee_lines") or []:
        order.add(line["id"], number(line.get("total")), number(line.get("total_tax")),
                  product_ref=FEE_REF, product_name=line.get("name"))
    if not order.rows:      # Un pedido vacío: que sustituya a lo que hubiera de él.
        order.add("total", Decimal(0), Decimal(0), status="cancelled")
    for refund in refunds:
        _refund(order, raw, refund)
    return order


def _refund(order: Order, raw: dict, refund: dict) -> None:
    """Una devolución: sus artículos y su envío, y lo que se devuelva sin decir de qué."""
    when = {"transaction_date": _moment(refund["date_created_gmt"]), "status": "refund", "discount_reason": None}
    explained = Decimal(0)
    lines = [(line, _product(line) | {"quantity": -abs(number(line.get("quantity")))})
             for line in refund.get("line_items") or []]
    lines += [(line, {"product_ref": SHIPPING_REF, "product_name": line.get("method_title")})
              for line in refund.get("shipping_lines") or []]
    lines += [(line, {"product_ref": FEE_REF, "product_name": line.get("name")})
              for line in refund.get("fee_lines") or []]
    for line, more in lines:
        total, tax = -abs(number(line.get("total"))), -abs(number(line.get("total_tax")))
        if total or tax or more.get("quantity"):
            order.add(line["id"], total, tax, **(when | more))
            explained += total + tax
    rest = -abs(number(refund.get("amount"))) - explained
    if rest < Decimal("-0.01"):
        net, tax = without_tax(rest, number(raw.get("total")), number(raw.get("total_tax")))
        order.add(f"{refund['id']}-resto", net, tax, **when, product_name="Reembolso")


def _product(line: dict) -> dict:
    return {"product_ref": line.get("sku") or f"ID-{line.get('variation_id') or line.get('product_id') or line['id']}",
            "product_name": line.get("name")}


def _moment(text: str) -> datetime:
    """Las fechas «gmt» llegan sin decir la zona."""
    found = datetime.fromisoformat(text)
    return found if found.tzinfo else found.replace(tzinfo=timezone.utc)
