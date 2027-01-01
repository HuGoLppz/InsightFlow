"""Formato de las cargas y sus incidencias en la API."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field, model_validator

from app import i18n
from app.i18n import Translated
from app.models import BatchStatus
from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.auto_confirm import Reason as ReviewReason
from app.services.imports.issues import Level
from app.services.imports.profile import ImportProfile
from app.services.indicators import NET_SALES_TYPES


class BatchSummaryOut(BaseModel):
    """El resumen de una carga (T38): los mismos campos que ImportSummary (pipeline.py).

    Los valores por defecto son para leer resúmenes guardados antes de que existiera
    algún campo; en la respuesta están siempre todos.
    """
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    file_name: str = ""
    file_sha256: str = ""
    rows_read: int = 0
    rows_imported: int = 0
    rows_with_errors: int = 0
    rows_with_warnings: int = 0
    rows_discarded: int = 0             # Vacías más copias de la misma línea.
    rows_empty: int = 0
    rows_duplicate_line_id: int = 0
    line_type_counts: dict[LineType, int] = {}
    # Moneda -> tipo de línea -> importe, como texto. Vacío en cargas antiguas (T37).
    amount_by_currency: dict[str, dict[LineType, Decimal]] = {}
    lines_without_customer: int = 0
    # Ventas, anulaciones y devoluciones sin coste; null si el perfil no lo lee (D79).
    lines_without_cost: int | None = None
    lines_with_forced_sign: int = 0
    product_refs_uppercased: int = 0
    cancellations_without_prior_sale: int = 0
    possible_duplicates: int = 0
    currencies: list[str] = []
    first_transaction: str | None = None        # ISO 8601, en UTC.
    last_transaction: str | None = None
    lines_already_imported: int = 0     # Quitadas al confirmar solo las nuevas (D137).


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: BatchStatus
    source_filename: str
    source_size_bytes: int
    profile_id: uuid.UUID | None
    # Resumen del importador (IMPORT_FORMAT.md §2.7). Vacío hasta que se procesa.
    summary: BatchSummaryOut | None
    failure_reason: str | None
    created_by: uuid.UUID | None
    # D93: nombre de la clave con la que la subió un programa; null si la subió una persona.
    uploaded_with_key: str | None = None
    created_at: datetime
    confirmed_at: datetime | None
    # D138: la confirmó el trabajador; o, si se quedó para revisar, por qué (auto_confirm.Reason).
    auto_confirmed: bool = False
    review_reason: ReviewReason | None = None
    discarded_at: datetime | None
    reverted_at: datetime | None
    # Revertida o descartada: cuándo terminó el borrado de sus líneas y su archivo.
    purged_at: datetime | None

    @computed_field
    @property
    def net_sales(self) -> dict[str, Decimal]:
        """Las ventas netas de la carga por moneda, sin sumarlas (D1, D24)."""
        return {currency: sum((by_type.get(t, Decimal(0)) for t in NET_SALES_TYPES), Decimal(0))
                for currency, by_type in (self.summary.amount_by_currency if self.summary else {}).items()}

    @model_validator(mode="wrap")
    @classmethod
    def _failure_in_this_language(cls, batch, build):
        """El motivo de una carga fallida se guarda en español y como código y datos (D119)."""
        out = build(batch)
        saved = getattr(batch, "failure_i18n", None)
        if saved is not None:
            out.failure_reason = i18n.render(i18n.load(saved, out.failure_reason))
        return out


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Level
    code: str
    message: Translated
    row: int | None      # Fila del archivo; vacía si la incidencia es de toda la carga.
    field: str | None


class OverlappingBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: uuid.UUID
    source_filename: str
    lines: int           # Líneas de la carga consultada que ya están en esta otra.
    first_day: date      # En la zona horaria de la empresa.
    last_day: date


class OverlapsOut(BaseModel):
    """Líneas de una carga que ya están en otras confirmadas (D69)."""
    model_config = ConfigDict(from_attributes=True)

    lines: int           # Cada línea una vez, aunque esté en varias cargas.
    batches: list[OverlappingBatchOut]
    # Las que se quitarían al confirmar solo las nuevas (D137). Menos que `lines` si el archivo
    # repite una venta idéntica más veces de las que ya está.
    removable: int = 0


class IssuePage(BaseModel):
    total: int           # Incidencias que cumplen el filtro, en todas las páginas.
    items: list[IssueOut]
    # Para la página siguiente: se envía como `cursor`. Vacío si no hay más (tarea E7).
    next_cursor: str | None


class BatchPage(BaseModel):
    items: list[BatchOut]
    next_cursor: str | None


# --- Inspección de un archivo, para el asistente (T36) ---------------------------

class ReadingOut(BaseModel):
    """Cómo se ha leído el archivo: lo indicado por el usuario o lo detectado."""
    model_config = ConfigDict(from_attributes=True)

    encoding: str | None          # Solo CSV.
    csv_delimiter: str | None     # Solo CSV.
    skip_rows: int                # Filas antes de la cabecera.
    sheet_name: str | None        # Solo Excel.


class ProfileFitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    fits: bool                    # El perfil lee el archivo y tiene todas sus columnas.
    missing_columns: list[str]
    problem: Translated | None    # Por qué el perfil no puede ni leer el archivo.


class TemplateQuestionsOut(BaseModel):
    """Lo que el archivo no dice y hay que preguntar antes de crear el perfil (D97)."""

    model_config = ConfigDict(from_attributes=True)

    currency: bool
    tax_rate: bool
    decimal_separator: bool
    date_formats: list[str]       # Entre cuáles elegir; vacía si ya se sabe. "" = ISO 8601.
    statuses: list[str]           # Estados del archivo que la plantilla no conoce.


class TemplateFitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    fits: bool
    missing_columns: list[str]
    definition: ImportProfile     # La plantilla ajustada a este archivo.
    questions: TemplateQuestionsOut


class ColumnFormatOut(BaseModel):
    """Cómo están escritos los valores de una columna; lo dudoso se pregunta (D133)."""
    model_config = ConfigDict(from_attributes=True)

    numeric: bool
    decimal: Literal[".", ","] | None    # null: ningún valor lo dice.
    ambiguous: bool                      # Hay valores como «1.234» y ninguno lo aclara.
    dates: list[str]                     # Formatos que leen todos sus valores; "" = ISO 8601.


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    format: Literal["csv", "xlsx"]
    sheets: list[str]             # Hojas del Excel, en su orden. Vacía en un CSV.
    reading: ReadingOut
    columns: list[str]
    sample_rows: list[list[str | None]]   # Las primeras filas, como texto; vacío = null.
    # Valores distintos de cada columna en las filas recorridas; null si son demasiados.
    distinct_values: dict[str, list[str] | None]
    rows_scanned: int
    scan_complete: bool           # false: el archivo sigue después de las filas recorridas.
    profiles: list[ProfileFitOut]
    suggestions: dict[str, str]   # Campo interno -> columna que parece corresponderle (D39).
    templates: list[TemplateFitOut]
    column_formats: dict[str, ColumnFormatOut]


# --- Qué trae un archivo que se reconoce (D133) -----------------------------------

class OverviewOut(BaseModel):
    """Las ventas de un archivo leído con un perfil de la empresa, sin importarlo."""
    model_config = ConfigDict(from_attributes=True)

    rows_read: int
    rows_with_errors: int                # Se quedarían fuera.
    warnings: int                        # Filas que entrarían con una advertencia.
    sales: int                           # Líneas de venta.
    orders: int | None                   # Pedidos con alguna venta; null si alguna no trae pedido.
    net_sales: dict[str, Decimal]        # Ventas netas por moneda, sin sumarlas (D24).
    first_transaction: datetime | None   # En UTC.
    last_transaction: datetime | None
    complete: bool                       # false: el archivo sigue después de las filas leídas.


# --- Vista previa de un perfil, para el asistente --------------------------------

class PreviewLineOut(BaseModel):
    """Una línea como quedaría al importarla (IMPORT_FORMAT.md §1). Importes como texto."""
    model_config = ConfigDict(from_attributes=True)

    source_row_number: int
    transaction_date: datetime    # En UTC.
    line_type: LineType
    amount: Decimal               # Sin impuestos (D10) y después de descuentos (D11).
    currency: str
    external_line_id: str | None
    document_id: str | None
    customer_ref: str | None
    product_ref: str | None
    product_name: str | None
    product_category: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    country_code: str | None
    country_label: str | None
    region: str | None
    status: LineStatus | None
    status_label: str | None
    discount_amount: Decimal | None
    tax_amount: Decimal | None
    cost_amount: Decimal | None   # De toda la línea y con su signo (D79).
    store: str | None             # Tal como venían (D80).
    channel: str | None
    seller: str | None
    supplier: str | None          # D105.
    brand: str | None
    payment_method: str | None    # D106.
    discount_reason: str | None   # D123.
    product_model: str | None     # D124.
    product_size: str | None
    product_color: str | None
    tax_rate: Decimal | None      # Porcentaje (D101).
    customer_email: str | None    # Quien prueba el perfil ya tiene el archivo delante (D107).
    customer_name: str | None     # D142.


class PreviewSummaryOut(BaseModel):
    """Recuento de las filas de la vista previa. Sin importes: se sumarían monedas (D24)."""
    model_config = ConfigDict(from_attributes=True)

    rows_read: int
    rows_imported: int
    rows_with_errors: int
    rows_with_warnings: int
    rows_discarded: int
    line_type_counts: dict[LineType, int]
    currencies: list[str]


class PreviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lines: list[PreviewLineOut]
    # Las de cada fila, en orden, y al final las notas sobre las filas de la vista previa.
    issues: list[IssueOut]
    summary: PreviewSummaryOut
    complete: bool                # false: el archivo sigue después de las filas probadas.
