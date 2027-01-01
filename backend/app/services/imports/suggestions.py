"""Qué columna del archivo parece corresponder a cada campo interno (D39).

Solo por el nombre de la columna, comparado sin mayúsculas, acentos, espacios ni
signos con una lista de nombres habituales en español y en inglés. Son
sugerencias: el asistente las muestra como tales y el usuario las revisa.

Ante la duda no se sugiere nada (InsightFlow.md §6.2: nada ambiguo se importa en
silencio):
- un nombre que puede ser dos campos («IVA»: ¿el tipo o la cuota?) no está en la lista;
- si dos columnas encajan con el mismo campo, no se sugiere ninguna.
"""

from __future__ import annotations

import re
import unicodedata

from app.services.imports.canonical import MAPPABLE_FIELDS

# Nombres ya normalizados (ver `normalized`).
NAMES: dict[str, frozenset[str]] = {field: frozenset(names) for field, names in {
    "transaction_date": {
        "fecha", "date", "invoicedate", "fechafactura", "fechaventa", "fechapedido", "orderdate",
        "transactiondate", "fechaoperacion", "fechahora", "datetime", "saledate", "fechadocumento"},
    "transaction_time": {"hora", "time", "horaventa"},
    "amount": {"montant", 
        "importe", "amount", "total", "importetotal", "importelinea", "totallinea", "linetotal",
        "totalamount"},
    "quantity": {"quantite", "cantidad", "unidades", "quantity", "qty", "uds", "units", "cant"},
    "unit_price": {"prixunitaire", "precio", "preciounitario", "unitprice", "price", "pvp", "precioventa"},
    "document_id": {"commande", "numerocommande", 
        "factura", "ticket", "pedido", "invoice", "invoiceno", "invoicenumber", "invoiceid", "order",
        "orderid", "orderno", "ordernumber", "numfactura", "numerofactura", "nofactura", "nfactura",
        "numpedido", "numeropedido", "nopedido", "documento", "document", "documentid", "numticket",
        "noticket"},
    "external_line_id": {"idlinea", "lineid", "lineaid", "lineitemid"},
    "customer_ref": {
        "cliente", "customer", "customerid", "idcliente", "codcliente", "codigocliente", "client",
        "clientid", "customercode", "nocliente", "numcliente"},
    "product_ref": {"code", "codeproduit", 
        "codigo", "sku", "stockcode", "referencia", "ref", "productid", "productcode",
        "codigoproducto", "codproducto", "codigoarticulo", "codarticulo", "itemcode", "itemid"},
    "product_name": {"produit", "nomduproduit", 
        "descripcion", "description", "producto", "product", "articulo", "nombreproducto",
        "productname", "concepto", "nombrearticulo", "itemname", "item"},
    "product_category": {"categorie", 
        "categoria", "category", "productcategory", "categoriaproducto", "familia",
        "familiaproducto"},
    "country": {"pays", "pais", "country", "countrycode", "codigopais"},
    "region": {
        "region", "provincia", "province", "comunidadautonoma"},
    "currency": {"devise", "moneda", "currency", "divisa", "currencycode"},
    "status": {"statut", "estado", "status", "orderstatus", "estadopedido"},
    "discount_amount": {"remise", "descuento", "discount", "dto", "importedescuento", "discountamount"},
    "tax_amount": {"taxe", "taxes", 
        "cuotaiva", "importeiva", "impuesto", "impuestos", "tax", "taxamount", "importeimpuesto"},
    "tax_rate": {"tauxdetaxe", 
        "ivapct", "tipoiva", "taxrate", "porcentajeiva", "pctiva", "ivaporcentaje", "tipoimpositivo",
        "vatrate", "taxpct"},
    # El de la línea o el de una unidad: el asistente lo pregunta siempre (D79).
    "cost_amount": {"cout", "coutunitaire", 
        "coste", "costo", "cost", "costetotal", "costototal", "totalcost", "costelinea",
        "costolinea", "linecost", "importecoste", "importecosto", "costamount", "costeunitario",
        "costounitario", "costeunidad", "costounidad", "costeporunidad", "costoporunidad",
        "unitcost", "costperunit", "costperitem", "costprice", "preciocoste", "preciocosto",
        "preciodecoste", "preciodecosto", "cogs"},
    "store": {"magasin", 
        "tienda", "store", "shop", "sucursal", "establecimiento", "puntodeventa", "puntoventa",
        "nombretienda", "codtienda", "codigotienda", "idtienda", "storename", "storeid",
        "storecode", "shopname", "branch"},
    "channel": {
        "canal", "channel", "canaldeventa", "canalventa", "canaldeventas", "canalventas",
        "saleschannel", "channelname"},
    "seller": {"vendeur", 
        "vendedor", "vendedora", "seller", "salesperson", "salesrep", "salesman", "comercial",
        "dependiente", "empleado", "cajero", "nombrevendedor", "codvendedor", "codigovendedor",
        "idvendedor", "sellername", "sellerid", "cashier"},
    # «Vendor» no está: unos programas llaman así al proveedor y otros a la marca.
    "supplier": {"fournisseur", 
        "proveedor", "supplier", "nombreproveedor", "codproveedor", "codigoproveedor",
        "idproveedor", "suppliername", "suppliercode", "supplierid"},
    "brand": {"marque", 
        "marca", "brand", "nombremarca", "codmarca", "codigomarca", "idmarca", "marcaproducto",
        "brandname", "productbrand"},
    "payment_method": {"moyendepaiement", "modedepaiement", 
        "formadepago", "formapago", "metododepago", "metodopago", "mediodepago", "mediopago",
        "tipodepago", "tipopago", "paymentmethod", "paymenttype"},
    # «Descuento» y «Motivo» no están: el primero es un importe, y el segundo puede ser el de una
    # devolución.
    "discount_reason": {"codepromo", "codedereduction", "motifdelaremise",
        "cupon", "codigocupon", "codcupon", "coupon", "coupons", "couponcode", "discountcode",
        "codigodescuento", "codigodedescuento", "motivodescuento", "motivodeldescuento",
        "promocion", "nombrepromocion", "codigopromocion", "codigopromocional", "promotion",
        "promocode", "promotioncode", "promotionname", "voucher", "vouchercode", "discountreason"},
    # Ni «Estilo» ni «Medida»: no dicen siempre lo mismo.
    "product_model": {"modele",
        "modelo", "model", "productmodel", "modeloproducto", "codmodelo", "codigomodelo",
        "referenciamodelo", "refmodelo", "stylecode", "modelcode", "modelname", "nombremodelo"},
    "product_size": {"taille", "talla", "size", "productsize", "tallaproducto"},
    "product_color": {"couleur", "color", "colour", "productcolor", "productcolour",
        "colorproducto", "nombrecolor"},
    # «Nombre» a secas no está: puede ser el del producto.
    "customer_name": {"nomduclient", "nomclient",
        "nombrecliente", "nombredelcliente", "nombreyapellidos", "razonsocial", "customername",
        "clientname", "customerfullname", "billingname"},
    "customer_email": {"emailduclient", "courrielduclient", 
        "email", "correo", "correoelectronico", "emailcliente", "correocliente",
        "correodelcliente", "customeremail", "clientemail", "emailaddress"},
}.items()}

_FIELD_OF_NAME = {name: field for field, names in NAMES.items() for name in names}
assert len(_FIELD_OF_NAME) == sum(map(len, NAMES.values())), "un nombre no puede ser de dos campos"  # i18n: no
assert set(NAMES) <= MAPPABLE_FIELDS
_NOT_ALPHANUMERIC = re.compile(r"[^0-9a-z]+")


def normalized(name: str) -> str:
    """«Nº Factura» -> «nofactura»; «IVA %» -> «ivapct»."""
    text = unicodedata.normalize("NFKD", name.replace("%", "pct")).casefold()
    text = "".join(char for char in text if not unicodedata.combining(char))
    return _NOT_ALPHANUMERIC.sub("", text)


def suggest_columns(columns: list) -> dict[str, str]:
    """Campo interno -> columna, solo para los campos con una única columna candidata."""
    candidates: dict[str, list[str]] = {}
    for column in columns:
        if isinstance(column, str) and (field := _FIELD_OF_NAME.get(normalized(column))):
            candidates.setdefault(field, []).append(column)
    return {field: found[0] for field, found in candidates.items() if len(found) == 1}
