"""Perfiles, cargas y líneas de venta (InsightFlow.md §6 y §9, IMPORT_FORMAT.md §1)."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
                        Identity, Index, Integer, Numeric, SmallInteger, Text, UniqueConstraint, false, func, text)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.issues import Level

from .base import Base, created_at, text_enum, uuid_pk

# D7: importes y precios con 4 decimales; cantidades con 3 (venta por peso o medida).
Money = Numeric(18, 4)
Quantity = Numeric(14, 3)


class BatchStatus(StrEnum):
    """Ciclo de vida de una carga (T9, D20).

    queued -> processing -> pending_review -> confirmed -> reverted

    El procesamiento puede acabar en failed, y una carga pendiente de revisar
    se puede descartar (discarded), igual que una en cola o fallida. Solo las
    cargas confirmadas cuentan en los análisis.
    """
    QUEUED = "queued"                   # Archivo guardado, esperando al trabajador.
    PROCESSING = "processing"           # Un trabajador la está importando.
    PENDING_REVIEW = "pending_review"   # Importada: el usuario revisa el informe.
    CONFIRMED = "confirmed"             # Cuenta en los análisis.
    DISCARDED = "discarded"             # El usuario no la quiso; sin líneas ni archivo.
    FAILED = "failed"                   # No se pudo importar; failure_reason dice por qué.
    REVERTED = "reverted"               # Estuvo confirmada y se deshizo; sin líneas ni archivo.


# Cargas que hacen saltar el aviso de archivo repetido (D4, regla 3 de la tarea 3.4).
ACTIVE_BATCH_STATUSES = (BatchStatus.QUEUED, BatchStatus.PROCESSING,
                         BatchStatus.PENDING_REVIEW, BatchStatus.CONFIRMED)


class ImportProfile(Base):
    """Perfil de importación de una empresa, guardado como JSON (decisión T2)."""
    __tablename__ = "import_profiles"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    # D63: archivado, ya no se ofrece al importar. Las cargas que lo usaron lo conservan.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D138: sus cargas se confirman solas si no hay nada que mirar (imports/auto_confirm.py).
    auto_confirm: Mapped[bool] = mapped_column(default=False, server_default=false())

    __table_args__ = (
        UniqueConstraint("company_id", "name"),
        # Destino de la clave foránea compuesta de import_batches.
        UniqueConstraint("id", "company_id"),
    )


class ImportBatch(Base):
    """Una carga: un archivo importado, con qué perfil y con qué resultado."""
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    # Perfil guardado que se usó, si lo hay. Los perfiles incluidos en el código no tienen fila.
    profile_id: Mapped[uuid.UUID | None]
    # Copia exacta del perfil usado: si el perfil cambia después, la carga sigue
    # explicando cómo se interpretó su archivo (InsightFlow.md §12).
    profile_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    source_filename: Mapped[str] = mapped_column(Text)
    source_sha256: Mapped[str] = mapped_column(Text)
    source_size_bytes: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[BatchStatus] = mapped_column(
        text_enum(BatchStatus, "status"), default=BatchStatus.QUEUED)
    # Resumen del importador; vacío hasta que se procesa la carga.
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Veces que un trabajador ha empezado a procesarla (regla 4 de la tarea 3.4).
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Último latido del trabajador que la procesa (etapa E, tarea E5). Sin latido
    # durante un rato, la carga se da por abandonada.
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    # El mismo motivo como código y datos, para decirlo en otro idioma (D119, app/i18n).
    failure_i18n: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    # D93: el nombre de la clave con la que llegó; vacío si la subió una persona.
    uploaded_with_key: Mapped[str | None] = mapped_column(Text)
    # D141: la trajo esta conexión. Al confirmarla, sus pedidos sustituyen a sus versiones anteriores.
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("shop_connections.id", ondelete="SET NULL"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D138: la confirmó el trabajador. Si su perfil lo pide y se quedó para revisar, por qué.
    auto_confirmed: Mapped[bool] = mapped_column(default=False, server_default=false())
    review_reason: Mapped[str | None] = mapped_column(Text)
    discarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reverted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Cuándo terminó el trabajador de borrar las líneas y el archivo de una carga
    # revertida o descartada (etapa E, tarea E4). Vacío mientras quede algo por borrar.
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        # El perfil tiene que ser de la misma empresa que la carga. Sin ON DELETE:
        # un perfil usado por alguna carga no se puede borrar.
        ForeignKeyConstraint(["profile_id", "company_id"],
                             ["import_profiles.id", "import_profiles.company_id"]),
        # Destino de la clave foránea compuesta de sales_lines.
        UniqueConstraint("id", "company_id"),
        # Para saber si la empresa ya importó este archivo (D4).
        Index(None, "company_id", "source_sha256"),
        CheckConstraint("source_sha256 ~ '^[0-9a-f]{64}$'", name="source_sha256_hex"),
        CheckConstraint("source_size_bytes >= 0", name="source_size_not_negative"),
        CheckConstraint("(status = 'reverted') = (reverted_at IS NOT NULL)",
                        name="reverted_at_matches_status"),
        # Una carga revertida estuvo confirmada: conserva la fecha de confirmación.
        CheckConstraint("(status IN ('confirmed', 'reverted')) = (confirmed_at IS NOT NULL)",
                        name="confirmed_at_matches_status"),
        CheckConstraint("(status = 'discarded') = (discarded_at IS NOT NULL)",
                        name="discarded_at_matches_status"),
        # Una carga fallida dice por qué. Si después se descarta, conserva el motivo.
        CheckConstraint("status <> 'failed' OR failure_reason IS NOT NULL",
                        name="failed_has_reason"),
        CheckConstraint("status NOT IN ('pending_review', 'confirmed', 'reverted') "
                        "OR summary IS NOT NULL", name="summary_once_processed"),
        CheckConstraint("status <> 'processing' OR processing_started_at IS NOT NULL",
                        name="processing_has_start"),
        CheckConstraint("status <> 'processing' OR heartbeat_at IS NOT NULL",
                        name="processing_has_heartbeat"),
        CheckConstraint("attempts >= 0", name="attempts_not_negative"),
        CheckConstraint("purged_at IS NULL OR status IN ('reverted', 'discarded')",
                        name="purged_only_when_undone"),
        # La cola: el trabajador busca por estado y antigüedad.
        Index("ix_import_batches_queue", "created_at",
              postgresql_where=text("status IN ('queued', 'processing')")),
        # Historial de la empresa, la más reciente primero, por cursor (tarea E7).
        Index("ix_import_batches_history", "company_id", "created_at", "id"),
        Index(None, "connection_id", postgresql_where=text("connection_id IS NOT NULL")),
        # Lo que el trabajador tiene pendiente de borrar (tarea E4).
        Index("ix_import_batches_purge", "created_at",
              postgresql_where=text("status IN ('reverted', 'discarded') AND purged_at IS NULL")),
    )


class ImportedLine(Base):
    """Línea de venta en el modelo canónico (IMPORT_FORMAT.md §1.1), tal como se importó.

    No cambia nunca. Los análisis no leen de aquí, sino de SalesLine (models/merges.py), que
    aplica los códigos unidos (D118).
    """
    __tablename__ = "sales_lines"

    # Entero y no UUID: puede haber millones de líneas y nunca se exponen una a una.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    company_id: Mapped[uuid.UUID]
    import_batch_id: Mapped[uuid.UUID]

    source_row_number: Mapped[int] = mapped_column(Integer)
    # 0: la fila del archivo; 1 a 3: un importe de su pedido, en una línea propia (D97).
    row_part: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
    external_line_id: Mapped[str | None] = mapped_column(Text)
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    line_type: Mapped[LineType] = mapped_column(text_enum(LineType, "line_type"))
    document_id: Mapped[str | None] = mapped_column(Text)
    customer_ref: Mapped[str | None] = mapped_column(Text)
    product_ref: Mapped[str | None] = mapped_column(Text)
    product_name: Mapped[str | None] = mapped_column(Text)
    product_category: Mapped[str | None] = mapped_column(Text)
    quantity: Mapped[Decimal | None] = mapped_column(Quantity)
    unit_price: Mapped[Decimal | None] = mapped_column(Money)
    amount: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(Text)
    country_code: Mapped[str | None] = mapped_column(Text)
    country_label: Mapped[str | None] = mapped_column(Text)
    region: Mapped[str | None] = mapped_column(Text)
    store: Mapped[str | None] = mapped_column(Text)
    channel: Mapped[str | None] = mapped_column(Text)
    seller: Mapped[str | None] = mapped_column(Text)
    supplier: Mapped[str | None] = mapped_column(Text)
    brand: Mapped[str | None] = mapped_column(Text)
    payment_method: Mapped[str | None] = mapped_column(Text)
    # El cupón o la promoción (D123); el modelo, la talla y el color del producto (D124).
    discount_reason: Mapped[str | None] = mapped_column(Text)
    product_model: Mapped[str | None] = mapped_column(Text)
    product_size: Mapped[str | None] = mapped_column(Text)
    product_color: Mapped[str | None] = mapped_column(Text)
    # Dato personal (D107): solo sale en las listas de correo y en la descarga de todos los datos.
    customer_email: Mapped[str | None] = mapped_column(Text)
    customer_name: Mapped[str | None] = mapped_column(Text)     # Dato personal también (D142).
    status: Mapped[LineStatus | None] = mapped_column(text_enum(LineStatus, "status"))
    status_label: Mapped[str | None] = mapped_column(Text)
    discount_amount: Mapped[Decimal | None] = mapped_column(Money)
    tax_amount: Mapped[Decimal | None] = mapped_column(Money)
    # Porcentaje: 21 es un 21 %. Nulo si no lo dicen ni el archivo ni el perfil (D101).
    tax_rate: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    # Con el signo de la línea: una devolución devuelve también su coste (D79).
    cost_amount: Mapped[Decimal | None] = mapped_column(Money)

    __table_args__ = (
        # La línea es de la misma empresa que su carga: la base de datos impide
        # mezclar empresas aunque el código se equivoque. Al borrar la carga se
        # borran sus líneas.
        ForeignKeyConstraint(["import_batch_id", "company_id"],
                             ["import_batches.id", "import_batches.company_id"],
                             ondelete="CASCADE"),
        UniqueConstraint("import_batch_id", "source_row_number", "row_part"),
        # Casi todos los análisis filtran por empresa y periodo.
        Index(None, "company_id", "transaction_date"),
        # Para abrir un pedido por su número (D87).
        Index(None, "company_id", "document_id",
              postgresql_where=text("document_id IS NOT NULL")),
        # Para enseñar el nombre de un cliente junto a su código (D142).
        Index("ix_sales_lines_customer_name", "company_id", "customer_ref", "transaction_date",
              postgresql_where=text("customer_name IS NOT NULL")),
        CheckConstraint("source_row_number >= 1", name="source_row_number_positive"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="country_code_iso"),
        CheckConstraint("discount_amount >= 0", name="discount_amount_not_negative"),
        CheckConstraint("tax_rate >= 0 AND tax_rate <= 100", name="tax_rate_percentage"),
    )


class ImportIssue(Base):
    """Error, advertencia o nota de una carga (InsightFlow.md §6.6, IMPORT_FORMAT.md §2.7).

    Se guardan todas, también las de filas con error que no llegaron a ser líneas (D17):
    la carga tiene que poder explicar por qué falta cada fila.
    """
    __tablename__ = "import_issues"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    company_id: Mapped[uuid.UUID]
    import_batch_id: Mapped[uuid.UUID]
    level: Mapped[Level] = mapped_column(text_enum(Level, "level"))
    code: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    # El mismo mensaje como código y datos, para decirlo en otro idioma (D119, app/i18n).
    message_i18n: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    # Nulo en las notas que se refieren a toda la carga.
    source_row_number: Mapped[int | None] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        # Misma garantía que en sales_lines: la incidencia es de la empresa de su carga.
        ForeignKeyConstraint(["import_batch_id", "company_id"],
                             ["import_batches.id", "import_batches.company_id"],
                             ondelete="CASCADE"),
        # Orden y paginación por cursor de las incidencias (tarea E7): las de toda
        # la carga, sin fila, primero.
        Index("ix_import_issues_page", "import_batch_id",
              text("coalesce(source_row_number, 0)"), "id"),
        CheckConstraint("source_row_number >= 1", name="source_row_number_positive"),
    )


class SalesBucket(Base):
    """Totales de una carga y moneda en un tramo de 15 minutos UTC (etapa E, tarea E2).

    Los mantiene la base de datos: un disparador los suma al insertar líneas y los
    borra al borrar las líneas de la carga (migración de la tarea E2). Los
    indicadores leen de aquí en lugar de recorrer las líneas.

    15 minutos porque todas las zonas horarias actuales tienen un desfase múltiplo
    de 15 minutos: un día local de cualquier empresa es una suma exacta de tramos.
    """
    __tablename__ = "sales_buckets"

    import_batch_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(Text, primary_key=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    company_id: Mapped[uuid.UUID]
    line_count: Mapped[int] = mapped_column(BigInteger)
    # Ventas netas (D1) y cuántas líneas las forman.
    net_amount: Mapped[Decimal] = mapped_column(Numeric)
    net_line_count: Mapped[int] = mapped_column(BigInteger)
    # Unidades netas (D24).
    units: Mapped[Decimal] = mapped_column(Numeric)
    sales_without_document: Mapped[int] = mapped_column(BigInteger)
    unit_lines_without_quantity: Mapped[int] = mapped_column(BigInteger)
    # De las líneas de las ventas netas que traen su coste: cuánto suman, cuánto cuestan y
    # cuántas son (D79). Margen = costed_net_amount - cost_amount.
    costed_net_amount: Mapped[Decimal] = mapped_column(Numeric, server_default="0")
    cost_amount: Mapped[Decimal] = mapped_column(Numeric, server_default="0")
    costed_line_count: Mapped[int] = mapped_column(BigInteger, server_default="0")
    first_transaction_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(["import_batch_id", "company_id"],
                             ["import_batches.id", "import_batches.company_id"],
                             ondelete="CASCADE"),
        Index(None, "company_id", "bucket_start"),
    )


class SalesDocument(Base):
    """Documentos con alguna venta, por carga, moneda y tramo (etapa E, tarea E2).

    Para contar pedidos (D24) sin recorrer las líneas: un documento cuenta una vez
    aunque aparezca en varios tramos o cargas (COUNT DISTINCT).
    """
    __tablename__ = "sales_documents"

    import_batch_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(Text, primary_key=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    document_id: Mapped[str] = mapped_column(Text, primary_key=True)
    company_id: Mapped[uuid.UUID]

    __table_args__ = (
        ForeignKeyConstraint(["import_batch_id", "company_id"],
                             ["import_batches.id", "import_batches.company_id"],
                             ondelete="CASCADE"),
        Index(None, "company_id", "bucket_start"),
    )


class SearchEntry(Base):
    """Un cliente, un producto (con uno de sus nombres) o un pedido de una carga, para el
    buscador (D87). Los mantiene la base de datos con disparadores, como SalesBucket.
    """
    __tablename__ = "search_entries"

    import_batch_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(Text, primary_key=True)     # customer, product u order.
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name_key: Mapped[str] = mapped_column(Text, primary_key=True)  # md5 del nombre: puede ser largo.
    currency: Mapped[str] = mapped_column(Text, primary_key=True)  # Vacía en los pedidos.
    company_id: Mapped[uuid.UUID]
    name: Mapped[str] = mapped_column(Text)                        # Vacío si no hay.
    lines: Mapped[int] = mapped_column(BigInteger)
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(["import_batch_id", "company_id"],
                             ["import_batches.id", "import_batches.company_id"],
                             ondelete="CASCADE"),
        Index(None, "company_id", "kind"),
    )
