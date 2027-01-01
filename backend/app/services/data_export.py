"""Todos los datos de una empresa en un ZIP, para llevárselos (D96).

Se va haciendo mientras se descarga: las ventas se leen por tandas y los archivos originales por
trozos, así que la memoria no crece con los datos y el ZIP no se guarda en el servidor.
"""

from __future__ import annotations

import json
import logging
import re
import zipfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path, PureWindowsPath
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.i18n import N_, _, day
from app.models import (BatchStatus, Company, ImportBatch, ImportProfile, SalesLine, StockItem,
                        StockSnapshot)
from app.services.access import CompanyAccess, Permission
from app.services.export import Column, Kind, csv_text
from app.services.imports.persistence import STATUS_LABELS, batch_prefix
from app.services.sales import counted_sales_lines
from app.services.storage import Storage, as_storage

logger = logging.getLogger(__name__)

_ROWS = 2_000           # Líneas por tanda.
_CHUNK = 1024 * 1024    # Bytes de un archivo original por trozo.
_BOM = "\ufeff"

# Columnas de ventas.csv: título, tipo y de dónde sale.
_SALES = (
    (N_("Fecha y hora"), Kind.TEXT, SalesLine.transaction_date),
    (N_("Tipo de línea"), Kind.TEXT, SalesLine.line_type),
    (N_("Pedido"), Kind.TEXT, SalesLine.document_id),
    (N_("Identificador de línea"), Kind.TEXT, SalesLine.external_line_id),
    (N_("Cliente"), Kind.TEXT, SalesLine.original_customer_ref),
    (N_("Cliente principal"), Kind.TEXT, SalesLine.customer_ref),
    (N_("Correo del cliente"), Kind.TEXT, SalesLine.customer_email),
    (N_("Nombre del cliente"), Kind.TEXT, SalesLine.customer_name),
    (N_("Código de producto"), Kind.TEXT, SalesLine.original_product_ref),
    (N_("Código de producto principal"), Kind.TEXT, SalesLine.product_ref),
    (N_("Producto"), Kind.TEXT, SalesLine.product_name),
    (N_("Categoría"), Kind.TEXT, SalesLine.product_category),
    (N_("Proveedor"), Kind.TEXT, SalesLine.supplier),
    (N_("Marca"), Kind.TEXT, SalesLine.brand),
    (N_("Modelo"), Kind.TEXT, SalesLine.product_model),
    (N_("Talla"), Kind.TEXT, SalesLine.product_size),
    (N_("Color"), Kind.TEXT, SalesLine.product_color),
    (N_("Cantidad"), Kind.NUMBER, SalesLine.quantity),
    (N_("Precio unitario"), Kind.NUMBER, SalesLine.unit_price),
    (N_("Importe"), Kind.AMOUNT, SalesLine.amount),
    (N_("Descuento"), Kind.AMOUNT, SalesLine.discount_amount),
    (N_("Motivo del descuento"), Kind.TEXT, SalesLine.discount_reason),
    (N_("Impuesto"), Kind.AMOUNT, SalesLine.tax_amount),
    (N_("Tipo de impuesto (%)"), Kind.NUMBER, SalesLine.tax_rate),
    (N_("Coste"), Kind.AMOUNT, SalesLine.cost_amount),
    (N_("Moneda"), Kind.TEXT, SalesLine.currency),
    (N_("Código de país"), Kind.TEXT, SalesLine.country_code),
    (N_("País"), Kind.TEXT, SalesLine.country_label),
    (N_("Región"), Kind.TEXT, SalesLine.region),
    (N_("Tienda"), Kind.TEXT, SalesLine.store),
    (N_("Canal"), Kind.TEXT, SalesLine.channel),
    (N_("Vendedor"), Kind.TEXT, SalesLine.seller),
    (N_("Forma de pago"), Kind.TEXT, SalesLine.payment_method),
    (N_("Estado"), Kind.TEXT, SalesLine.status_label),
    (N_("Fila del archivo"), Kind.NUMBER, SalesLine.source_row_number),
    (N_("Archivo"), Kind.TEXT, ImportBatch.source_filename),
)

_STOCK = ((N_("Fecha de la foto"), Kind.DATE), (N_("Archivo"), Kind.TEXT), (N_("Código de producto"), Kind.TEXT),
          (N_("Producto"), Kind.TEXT), (N_("Tienda"), Kind.TEXT), (N_("Cantidad"), Kind.NUMBER),
          (N_("Coste por unidad"), Kind.NUMBER), (N_("Moneda del coste"), Kind.TEXT))

README = N_("""Los datos de «{company}» en InsightFlow
Descargados el {now} (zona horaria {zone}).

ventas.csv
  Las líneas de venta de las cargas confirmadas, ya ordenadas en columnas. Es lo que cuenta en
  las cifras de InsightFlow. Separado por «;» y con coma decimal, como lo abre Excel en España.
  Importe: sin impuestos (si el archivo permitía saberlo), con los descuentos ya restados y en
  negativo cuando resta. Una hoja de Excel admite 1.048.575 filas: con más, ábrelo con otro
  programa. A un texto que empieza por =, +, - o @ se le pone un apóstrofo delante para que
  Excel no lo tome por una fórmula.
  «Cliente» y «Código de producto» son los que traía el archivo. Si los has unido a otro en
  InsightFlow, las columnas con «principal» llevan el código con el que cuentan.
  Si tus archivos traían el correo de los clientes, está aquí: guarda este ZIP con cuidado.

existencias.csv
  Las fotos de existencias que se conservan, si has subido alguna: un producto por fila.

cargas.csv
  Cada archivo que se subió, en qué estado está y cómo se llama aquí dentro. Si la última
  columna está vacía, ese archivo ya no se conserva (se borra al descartar o revertir).

originales/
  Los archivos tal como se subieron, también los de cargas sin confirmar. No se han tocado:
  ábrelos con cuidado si no sabes de dónde vienen.

perfiles/
  Cómo se leyó cada tipo de archivo: columnas, formatos y reglas, en formato JSON.

No van los miembros de la empresa ni sus cuentas.
""")


class _Sink:
    """Donde escribe el ZIP: guarda lo escrito hasta que se entrega. No se puede retroceder."""

    def __init__(self) -> None:
        self._parts: list[bytes] = []

    def write(self, data) -> int:
        self._parts.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        pass

    def take(self) -> Iterator[bytes]:
        data = b"".join(self._parts)
        self._parts.clear()
        if data:
            yield data


def generate(session: Session, *, access: CompanyAccess,
             storage: Storage | Path) -> Iterator[bytes]:
    """El ZIP, a trozos. Solo el propietario, también con la prueba acabada (D94)."""
    access.require(Permission.DOWNLOAD_ALL)
    storage = as_storage(storage)
    company = session.get(Company, access.company_id)
    zone = ZoneInfo(company.timezone)
    now = datetime.now(zone)
    sink = _Sink()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED) as archive:
        def entry(name: str):
            info = zipfile.ZipInfo(name, now.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            return archive.open(info, "w", force_zip64=True)    # Puede pasar de 4 GB.

        def write_text(name: str, content: str) -> None:
            with entry(name) as out:
                out.write((_BOM + content).encode("utf-8"))

        write_text(_("LEEME.txt"), _(README, company=company.name, zone=company.timezone,
                                now=_("{day} a las {time}", day=day(now), time=f"{now:%H:%M}")
                                ).replace("\n", "\r\n"))
        yield from sink.take()

        columns = [Column(_(title), kind) for title, kind, _source in _SALES]
        query = (counted_sales_lines(access)
                 .with_only_columns(*(source for *_, source in _SALES))
                 .order_by(SalesLine.transaction_date, SalesLine.id)
                 .execution_options(yield_per=_ROWS))
        with entry(_("ventas.csv")) as out:
            out.write((_BOM + csv_text([[c.title for c in columns]])).encode("utf-8"))
            for rows in session.execute(query).partitions():
                out.write(csv_text([_sale(row, zone) for row in rows], columns).encode("utf-8"))
                yield from sink.take()

        stock = session.execute(
            select(StockSnapshot.snapshot_date, StockSnapshot.filename, StockItem.product_ref,
                   StockItem.product_name, StockItem.store, StockItem.quantity, StockItem.unit_cost,
                   StockSnapshot.currency)
            .join(StockItem, (StockItem.snapshot_id == StockSnapshot.id)
                  & (StockItem.company_id == StockSnapshot.company_id))
            .where(StockSnapshot.company_id == access.company_id)
            .order_by(StockSnapshot.created_at, StockSnapshot.id, StockItem.product_ref,
                      StockItem.store_key)
            .execution_options(yield_per=_ROWS))
        columns = [Column(_(title), kind) for title, kind in _STOCK]
        out = None
        for rows in stock.partitions():
            if out is None:
                out = entry(_("existencias.csv"))
                out.write((_BOM + csv_text([[c.title for c in columns]])).encode("utf-8"))
            out.write(csv_text(rows, columns).encode("utf-8"))
            yield from sink.take()
        if out is not None:
            out.close()

        batches = list(session.scalars(select(ImportBatch)
                                       .where(ImportBatch.company_id == access.company_id)
                                       .order_by(ImportBatch.created_at, ImportBatch.id)))
        listed = []
        for batch in batches:
            names = []
            if batch.status not in (BatchStatus.DISCARDED, BatchStatus.REVERTED):
                for key in storage.keys(batch_prefix(batch)):
                    name = (f"{_('originales')}/{batch.created_at.astimezone(zone):%Y-%m-%d}_"
                            f"{batch.id.hex[-8:]}_{_safe_name(batch.source_filename)}")
                    try:
                        with storage.local_copy(key) as path, path.open("rb") as source, \
                                entry(name) as out:
                            while chunk := source.read(_CHUNK):
                                out.write(chunk)
                                yield from sink.take()
                        names.append(name)
                    except FileNotFoundError:
                        logger.warning("No está el archivo original de la carga %s", batch.id)
            listed.append([batch.source_filename, _(STATUS_LABELS[batch.status]),
                           f"{batch.created_at.astimezone(zone):%Y-%m-%d %H:%M}",
                           " ".join(names)])
        header = [_("Archivo"), _("Estado"), _("Subido"), _("Archivo en el ZIP")]
        columns = [Column(title, Kind.TEXT) for title in header]
        write_text(_("cargas.csv"), csv_text([header]) + csv_text(listed, columns))

        profiles = session.scalars(select(ImportProfile)
                                   .where(ImportProfile.company_id == access.company_id)
                                   .order_by(ImportProfile.name))
        for profile in profiles:
            content = {"name": profile.name, "archived": profile.archived_at is not None,
                       "definition": profile.definition}
            with entry(f"{_('perfiles')}/{_safe_name(profile.name)}_{profile.id.hex[-8:]}.json") as out:
                out.write(json.dumps(content, ensure_ascii=False, indent=2).encode("utf-8"))
        yield from sink.take()
    yield from sink.take()      # El índice del ZIP, que se escribe al cerrarlo.


def _sale(row, zone: ZoneInfo) -> list:
    moment, line_type, *rest = row
    return [f"{moment.astimezone(zone):%Y-%m-%d %H:%M:%S}", line_type.value, *rest]


def _safe_name(name: str) -> str:
    """Un nombre de archivo sin rutas ni caracteres que den problemas al descomprimir."""
    plain = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", PureWindowsPath(name).name).strip(" .")
    stem, dot, suffix = plain.rpartition(".")
    return (f"{stem[:100]}.{suffix[:10]}" if dot else plain[:100]) or _("archivo")
