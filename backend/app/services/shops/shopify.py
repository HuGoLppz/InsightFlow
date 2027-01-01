"""Pedidos de Shopify, con su API de administración (GraphQL) y una aplicación propia.

La persona crea la aplicación en su panel de desarrollo, con el permiso `read_orders`, y da su
identificador y su secreto; con ellos se pide una llave de un día en cada sincronización. Sin
`read_all_orders`, Shopify solo enseña los pedidos de los últimos 60 días. Hecho con la
documentación (https://shopify.dev/docs/api/admin-graphql): no se ha probado con una tienda real.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from app.services.shops import http
from app.services.shops.http import Problem, ShopError
from app.services.shops.rows import SHIPPING_REF, STATUSES, Order, number, without_tax

VERSION = "2026-10"
PAGE = 10               # Cada consulta puede costar 1.000 puntos como mucho.
TRIES = 6
SHOP = re.compile(r"[a-z0-9][a-z0-9-]*\.myshopify\.com")

_MONEY = "{ shopMoney { amount } }"
_LINES = f"""pageInfo {{ hasNextPage endCursor }} nodes {{
  id sku name vendor quantity originalTotalSet {_MONEY}
  discountAllocations {{ allocatedAmountSet {_MONEY} }} taxLines {{ priceSet {_MONEY} }}
  product {{ productType }} }}"""
_ORDERS = f"""query Orders($query: String!, $after: String, $first: Int!) {{
  orders(first: $first, after: $after, query: $query, sortKey: UPDATED_AT) {{
    pageInfo {{ hasNextPage endCursor }}
    nodes {{
      id name createdAt updatedAt cancelledAt displayFinancialStatus currencyCode taxesIncluded sourceName
      test email discountCodes paymentGatewayNames customer {{ id displayName }}
      shippingAddress {{ countryCodeV2 province }}
      subtotalPriceSet {_MONEY} totalPriceSet {_MONEY} totalTaxSet {_MONEY}
      lineItems(first: 30) {{ {_LINES} }}
      shippingLines(first: 3) {{ nodes {{ id title discountedPriceSet {_MONEY} taxLines {{ priceSet {_MONEY} }} }} }}
      refunds(first: 10) {{
        id createdAt totalRefundedSet {_MONEY}
        refundLineItems(first: 20) {{ nodes {{
          quantity subtotalSet {_MONEY} totalTaxSet {_MONEY} lineItem {{ id sku name vendor }} }} }} }} }} }} }}"""
_MORE_LINES = f"""query Lines($id: ID!, $after: String) {{
  order(id: $id) {{ lineItems(first: 100, after: $after) {{ {_LINES} }} }} }}"""
# Datos del cliente que Shopify puede no enseñar: el pedido llega igual, sin ellos.
_OPTIONAL = {"email", "customer", "shippingAddress", "product"}


class Shopify:
    def __init__(self, address: str, credentials: dict[str, str]) -> None:
        self.address, self.credentials = address, credentials
        self._token: str | None = None

    def check(self) -> None:
        self._ask("{ orders(first: 1) { nodes { id } } }", {})

    def orders(self, *, since: date, after: datetime | None) -> Iterator[Order]:
        """Los pedidos hechos desde `since` y cambiados desde `after`, el menos reciente primero."""
        query = f"created_at:>='{since.isoformat()}T00:00:00Z'"
        if after is not None:
            query += f" AND updated_at:>='{after.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}'"
        cursor = None
        while True:
            found = self._ask(_ORDERS, {"query": query, "after": cursor, "first": PAGE})
            try:
                page = found["orders"]
                for raw in page["nodes"]:
                    if not raw.get("test"):         # Los pedidos de prueba no son ventas.
                        yield read_order(raw, self._lines(raw))
                if not page["pageInfo"]["hasNextPage"]:
                    return
                cursor = page["pageInfo"]["endCursor"]
            except (KeyError, TypeError, ValueError, AttributeError):
                raise ShopError(Problem.UNEXPECTED) from None

    def _lines(self, raw: dict) -> list[dict]:
        found = raw["lineItems"]
        lines = list(found["nodes"])
        while found["pageInfo"]["hasNextPage"]:
            found = self._ask(_MORE_LINES, {"id": raw["id"], "after": found["pageInfo"]["endCursor"]}
                              )["order"]["lineItems"]
            lines += found["nodes"]
        return lines

    def _ask(self, query: str, variables: dict[str, Any]) -> dict:
        if self._token is None:
            self._token = self._new_token()
        body = json.dumps({"query": query, "variables": variables}).encode()
        for attempt in range(TRIES):
            reply = http.send(self.address, f"/admin/api/{VERSION}/graphql.json", method="POST", body=body,
                              headers={"Content-Type": "application/json", "X-Shopify-Access-Token": self._token}).body
            if not isinstance(reply, dict):
                break
            errors = reply.get("errors") or []
            errors = errors if isinstance(errors, list) else [{"message": errors}]
            codes = {(e.get("extensions") or {}).get("code") for e in errors}
            if "THROTTLED" in codes:
                time.sleep(2 * (attempt + 1))
                continue
            serious = [e for e in errors if not _OPTIONAL & {str(p) for p in e.get("path") or []}]
            if serious:
                raise ShopError(Problem.CREDENTIALS if "ACCESS_DENIED" in codes else Problem.UNEXPECTED)
            if isinstance(reply.get("data"), dict):
                return reply["data"]
            raise ShopError(Problem.CREDENTIALS if "ACCESS_DENIED" in codes else Problem.UNEXPECTED)
        raise ShopError(Problem.BUSY)

    def _new_token(self) -> str:
        form = urlencode({"grant_type": "client_credentials", "client_id": self.credentials["key"],
                          "client_secret": self.credentials["secret"]}).encode()
        try:
            reply = http.send(self.address, "/admin/oauth/access_token", method="POST", body=form,
                              headers={"Content-Type": "application/x-www-form-urlencoded"}).body
        except ShopError as error:
            # Con una clave que no vale responde 400, que aquí no es una respuesta rara.
            raise ShopError(Problem.CREDENTIALS if error.problem is Problem.UNEXPECTED else error.problem) from None
        token = reply.get("access_token") if isinstance(reply, dict) else None
        if not isinstance(token, str) or not token.isascii() or not token.isprintable():
            raise ShopError(Problem.CREDENTIALS)
        return token


def read_order(raw: dict, lines: list[dict]) -> Order:
    included = bool(raw["taxesIncluded"])
    status = "cancelled" if raw.get("cancelledAt") else (raw.get("displayFinancialStatus") or "pending").lower()
    place, customer = raw.get("shippingAddress") or {}, raw.get("customer") or {}
    email = (raw.get("email") or "").strip().lower() or None
    order = Order(raw["id"], _moment(raw["updatedAt"]), {
        "document_id": raw["name"], "transaction_date": _moment(raw["createdAt"]),
        "status": status if status in STATUSES else "pending", "currency": raw["currencyCode"],
        "customer_ref": email or (f"ID-{_tail(customer['id'])}" if customer.get("id") else None),
        "customer_email": email, "customer_name": customer.get("displayName") or None,
        "country": place.get("countryCodeV2"), "region": place.get("province"),
        "channel": CHANNELS.get(raw.get("sourceName"), "Shopify"),
        "payment_method": ", ".join(raw.get("paymentGatewayNames") or []) or None,
        "discount_reason": ", ".join(raw.get("discountCodes") or []) or None})
    total, tax = _money(raw["totalPriceSet"]), _money(raw["totalTaxSet"])
    gross = Decimal(0)
    for line in lines:
        discount = sum((_money(a["allocatedAmountSet"]) for a in line["discountAllocations"]), Decimal(0))
        taxes = _taxes(line)
        amount = _money(line["originalTotalSet"]) - discount
        gross += amount
        order.add(_tail(line["id"]), amount - taxes if included else amount, taxes,
                  quantity=number(line["quantity"]), discount_amount=discount,
                  product_category=(line.get("product") or {}).get("productType") or None, **_product(line))
    # Los artículos tienen que sumar lo que dice el pedido; si no, falta un descuento suyo.
    rest = _money(raw["subtotalPriceSet"]) - gross
    if abs(rest) > Decimal("0.01") and order.rows:
        net, share = without_tax(rest, total, tax) if included else (rest, Decimal(0))
        order.add("ajuste", net, share, product_name="Descuento del pedido")
    for line in raw["shippingLines"]["nodes"]:
        amount, taxes = _money(line["discountedPriceSet"]), _taxes(line)
        order.add(_tail(line["id"] or "envio"), amount - taxes if included else amount, taxes,
                  product_ref=SHIPPING_REF, product_name=line.get("title"))
    if not order.rows:
        order.add("total", Decimal(0), Decimal(0), status="cancelled")
    for refund in raw["refunds"]:
        _refund(order, refund, included, total, tax)
    return order


def _refund(order: Order, refund: dict, included: bool, total: Decimal, tax: Decimal) -> None:
    when = {"transaction_date": _moment(refund["createdAt"]), "status": "refund", "discount_reason": None}
    number_ = _tail(refund["id"])
    explained = Decimal(0)
    for at, line in enumerate(refund["refundLineItems"]["nodes"]):
        amount, taxes = abs(_money(line["subtotalSet"])), abs(_money(line["totalTaxSet"]))
        net = amount - taxes if included else amount
        explained += net + taxes
        order.add(f"{number_}-{at}", -net, -taxes, quantity=-abs(number(line["quantity"])), **when,
                  **_product(line["lineItem"]))
    # Lo devuelto sin decir de qué artículo (o el envío). Si se devolvió menos de lo que valían
    # los artículos, la diferencia se quedó en la tienda y vuelve a sumar.
    rest = abs(_money(refund["totalRefundedSet"])) - explained
    if abs(rest) > Decimal("0.01") and abs(_money(refund["totalRefundedSet"])) > 0:
        net, share = without_tax(-rest, total, tax)
        order.add(f"{number_}-resto", net, share, **when, product_name="Reembolso")


CHANNELS = {"web": "Online", "pos": "Tienda física", "shopify_draft_order": "Pedido manual"}


def _product(line: dict) -> dict:
    # Sin código, el nombre: el identificador de la línea es distinto en cada pedido.
    return {"product_ref": line.get("sku") or line["name"], "product_name": line["name"],
            "brand": line.get("vendor") or None}


def _taxes(line: dict) -> Decimal:
    return sum((_money(t["priceSet"]) for t in line["taxLines"]), Decimal(0))


def _money(value: dict) -> Decimal:
    return number(value["shopMoney"]["amount"])


def _tail(gid: str) -> str:
    """«gid://shopify/LineItem/123» -> «123»."""
    return gid.rsplit("/", 1)[-1].split("?")[0]


def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text)
