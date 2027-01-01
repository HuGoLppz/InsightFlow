"""Endpoints de las existencias (D102): el archivo, las fotos y la pantalla."""

import tempfile
import uuid
from dataclasses import asdict
from datetime import date, datetime
from itertools import islice
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Query, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.i18n import _
from app.api.analysis import PlaceDep, SavedDep, or_422
from app.api.api_keys import Uploader, get_uploader
from app.api.deps import CompanyAccessDep, SessionDep
from app.api.imports import _copy_limited, _supported_name
from app.models import CodeKind, Company
from app.schemas.stock import (LeadTimeIn, ReorderOut, StockInspectionOut, StockOptions, StockOut, StockPreviewOut,
                               StockProductOut, StockSnapshotOut)
from app.services import export, merges, reorder, stock, stock_file
from app.services.access import Permission
from app.services.export import Column, ExportFormat, Kind, Table
from app.services.imports.persistence import MAX_FILE_BYTES

router = APIRouter(prefix="/companies/{company_id}/stock", tags=["existencias"])

CoverageDays = Annotated[int, Query(ge=1, le=365)]

_FILES = {200: {"description": "El archivo", "content": {
    media.split(";")[0]: {"schema": {"type": "string", "format": "binary"}}
    for media in export.MEDIA_TYPES.values()}}}


def _options(text: str) -> tuple[stock_file.Options, str | None]:
    try:
        data = StockOptions.model_validate_json(text)
    except ValidationError as exc:
        raise RequestValidationError(
            [error | {"loc": ("body", *error["loc"])} for error in exc.errors(include_url=False)]
        ) from None
    values = data.model_dump()
    currency = values.pop("currency")
    return stock_file.Options(**values), currency


def _with_file(file: UploadFile, work):
    """Copia la subida, con el límite de tamaño de las ventas, y la borra al acabar."""
    _, suffix = _supported_name(file)
    with tempfile.TemporaryDirectory(prefix="insightflow-") as tmp:
        path = Path(tmp) / f"existencias{suffix}"
        _copy_limited(file, path, MAX_FILE_BYTES)
        return or_422(lambda: work(path))


@router.post("/inspect", response_model=StockInspectionOut)
def inspect_stock_file(
    file: UploadFile, access: CompanyAccessDep, session: SessionDep,
    sheet_name: Annotated[str | None, Form(min_length=1)] = None,
    encoding: Annotated[str | None, Form(min_length=1)] = None,
    csv_delimiter: Annotated[str | None, Form(min_length=1, max_length=1)] = None,
    skip_rows: Annotated[int | None, Form(ge=0, le=1000)] = None,
):
    """Lee el archivo sin guardar nada: sus columnas y cuál parece cada cosa."""
    access.require(Permission.IMPORT)
    options = stock_file.Options(columns={}, sheet_name=sheet_name, encoding=encoding,
                                 csv_delimiter=csv_delimiter, skip_rows=skip_rows)
    found = _with_file(file, lambda path: stock_file.inspect(path, options))
    before = stock.remembered(session, access=access)
    columns = before.get("columns", {})
    known = bool(columns) and all(column in found.columns for column in columns.values())
    delimiter = found.reading.csv_delimiter
    decimal = (before.get("decimal_separator") if known else None) or (
        "," if delimiter in (";", None) else ".")
    return StockInspectionOut(
        format=found.format, sheets=found.sheets, sheet_name=found.reading.sheet_name,
        encoding=found.reading.encoding, csv_delimiter=delimiter, skip_rows=found.reading.skip_rows,
        columns=found.columns, sample_rows=found.sample_rows[:5],
        suggestions=columns if known else stock_file.suggest(found.columns), remembered=known,
        decimal_separator=decimal, default_currency=stock.default_currency(session, access=access),
        today=stock.today(session, access.company_id))


@router.post("/preview", response_model=StockPreviewOut)
def preview_stock_file(file: UploadFile, options: Annotated[str, Form()], access: CompanyAccessDep):
    """Cómo se leería todo el archivo: filas con error y productos. No guarda nada."""
    access.require(Permission.IMPORT)
    chosen, _ = _options(options)
    parsed = _with_file(file, lambda path: stock_file.parse(path, chosen))
    return StockPreviewOut(
        rows=parsed.rows, rows_with_errors=parsed.rows_with_errors,
        repeated_rows=parsed.repeated_rows, products=parsed.products,
        negative_products=parsed.negative_products, issues=parsed.issues,
        items=list(islice(parsed.items.values(), 20)))


@router.get("/snapshots", response_model=list[StockSnapshotOut])
def list_snapshots(access: CompanyAccessDep, session: SessionDep):
    """Las fotos que se conservan, la actual primero."""
    return stock.list_snapshots(session, access=access)


@router.post("/snapshots", response_model=StockSnapshotOut, status_code=status.HTTP_201_CREATED)
def confirm_snapshot(file: UploadFile, options: Annotated[str, Form()],
                     snapshot_date: Annotated[date, Form()], access: CompanyAccessDep,
                     session: SessionDep):
    """Guarda las existencias de ese día, que sustituyen a las anteriores como actuales."""
    access.require(Permission.IMPORT)
    chosen, currency = _options(options)
    filename, _ = _supported_name(file)
    parsed = _with_file(file, lambda path: stock_file.parse(path, chosen))
    currency = currency or stock.default_currency(session, access=access)
    return or_422(lambda: stock.save(session, access=access, filename=filename,
                                     snapshot_date=snapshot_date, currency=currency,
                                     options=chosen, parsed=parsed))


@router.post("/upload", response_model=StockSnapshotOut, status_code=status.HTTP_201_CREATED)
def upload_stock(file: UploadFile, uploader: Annotated[Uploader, Depends(get_uploader)],
                 session: SessionDep, snapshot_date: Annotated[date | None, Form()] = None):
    """Las existencias que sube un programa con su clave (D140), leídas como la última foto.

    Sin fecha, son las de hoy. Si no se puede leer más de un 5 % de las filas, no guarda nada."""
    uploader.require_kind("stock")
    access = uploader.access
    chosen, currency = stock.reading_for_key(session, access=access)
    filename, _suffix = _supported_name(file)
    parsed = _with_file(file, lambda path: stock_file.parse(path, chosen))

    def keep():
        stock.check_for_key(parsed)
        return stock.save(session, access=access, filename=filename, options=chosen, parsed=parsed,
                          snapshot_date=snapshot_date or stock.today(session, access.company_id),
                          currency=currency, key_name=uploader.key_name)
    return or_422(keep)


@router.delete("/snapshots/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_snapshot(snapshot_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    stock.remove(session, access=access, snapshot_id=snapshot_id)


@router.get("", response_model=StockOut)
def get_stock(access: CompanyAccessDep, session: SessionDep, place: PlaceDep, saved: SavedDep,
              coverage_days: CoverageDays = stock.DEFAULT_COVERAGE_DAYS,
              category: str | None = None):
    """La foto actual junto a las ventas. Del lugar solo vale la tienda (`store`)."""
    def build() -> StockOut:
        result = stock.view(session, access=access, coverage_days=coverage_days,
                            category=category, place=place)
        return StockOut(**asdict(result), definitions=stock.DEFINITIONS)
    return saved.respond(build)


@router.get("/product", response_model=StockProductOut)
def get_product_stock(product_ref: str, access: CompanyAccessDep, session: SessionDep,
                      saved: SavedDep):
    """Las existencias de un producto, para su ficha."""
    def build() -> StockProductOut:
        result = stock.view(session, access=access)
        main = merges.main_code(session, access, CodeKind.PRODUCT, product_ref)     # D118.
        item = next((i for i in result.items if i.product_ref == main), None)
        return StockProductOut(
            snapshot_date=result.snapshot.snapshot_date if result.snapshot else None,
            item=None if item is None else asdict(item), days_used=result.days_used)
    return saved.respond(build)


@router.get("/export", response_class=Response, responses=_FILES)
def export_stock(access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                 coverage_days: CoverageDays = stock.DEFAULT_COVERAGE_DAYS,
                 category: str | None = None, format: ExportFormat = ExportFormat.CSV):
    """La tabla de existencias en CSV o Excel, con los mismos filtros."""
    access.require(Permission.EXPORT)
    result = or_422(lambda: stock.view(session, access=access, coverage_days=coverage_days,
                                       category=category, place=place))
    source = {"file": _("El archivo"), "sales": _("Las ventas"), None: None}
    table = Table(_("existencias"), [
        Column(_("Código"), Kind.TEXT), Column(_("Producto"), Kind.TEXT), Column(_("Categoría"), Kind.TEXT),
        Column(_("Existencias"), Kind.NUMBER), Column(_("Coste por unidad"), Kind.AMOUNT),
        Column(_("Valor"), Kind.AMOUNT), Column(_("Moneda"), Kind.TEXT), Column(_("Coste de"), Kind.TEXT),
        Column(_("Vendidas en 90 días"), Kind.NUMBER), Column(_("Cobertura (días)"), Kind.NUMBER),
        Column(_("Vendido (%)"), Kind.NUMBER), Column(_("Parado"), Kind.TEXT),
        Column(_("Días sin vender"), Kind.NUMBER)],
        [(i.product_ref, i.product_name, i.category, i.quantity, i.unit_cost, i.value, i.currency,
          source[i.cost_source], i.units_sold, i.coverage_days, i.sell_through,
          _("Sí") if i.stopped else _("No"), i.days_without_sale) for i in result.items])
    company = session.get(Company, access.company_id)
    day = result.snapshot.snapshot_date if result.snapshot else None
    if format is ExportFormat.CSV:
        content = export.to_csv(table)
    else:
        content = export.to_xlsx(table, [
            (_("Empresa"), company.name),
            (_("Fecha de la foto"), f"{day:%d/%m/%Y}" if day else _("Sin foto")),
            (_("Exportado"), f"{datetime.now(ZoneInfo(company.timezone)):%d/%m/%Y %H:%M}"),
            *((_("Cómo se calcula"), text) for text in stock.DEFINITIONS.values())])
    name = export.file_name([company.name, table.name, str(day or "")], format.value)
    return Response(content, media_type=export.MEDIA_TYPES[format], headers={
        "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# --- Qué pedir (D143) --------------------------------------------------------------

Safety = Annotated[int, Query(ge=0, le=180)]
Cover = Annotated[int, Query(ge=1, le=365)]


@router.get("/orders", response_model=ReorderOut)
def get_orders(access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
               safety_days: Safety = reorder.SAFETY_DAYS, cover_days: Cover = reorder.COVER_DAYS):
    """Qué conviene pedir y cuánto, y el total de cada proveedor. No se guarda: un plazo lo cambia."""
    found = or_422(lambda: reorder.plan(session, access=access, safety_days=safety_days,
                                        cover_days=cover_days, place=place))
    return ReorderOut(**asdict(found), definitions=reorder.DEFINITIONS)


@router.put("/orders/lead-time", status_code=status.HTTP_204_NO_CONTENT)
def put_lead_time(data: LeadTimeIn, access: CompanyAccessDep, session: SessionDep):
    """Cuántos días tarda en servir un proveedor."""
    or_422(lambda: reorder.set_lead_time(session, access=access, supplier=data.supplier, days=data.days))


@router.get("/orders/export", response_class=Response, responses=_FILES)
def export_orders(access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                  safety_days: Safety = reorder.SAFETY_DAYS, cover_days: Cover = reorder.COVER_DAYS,
                  supplier: str | None = None, format: ExportFormat = ExportFormat.XLSX):
    """La lista de lo que conviene pedir, de un proveedor o de todos."""
    access.require(Permission.EXPORT)
    found = or_422(lambda: reorder.plan(session, access=access, safety_days=safety_days,
                                        cover_days=cover_days, place=place))
    table = Table(_("qué pedir"), [
        Column(_("Proveedor"), Kind.TEXT), Column(_("Código"), Kind.TEXT), Column(_("Producto"), Kind.TEXT),
        Column(_("Existencias"), Kind.NUMBER), Column(_("Venta diaria"), Kind.NUMBER),
        Column(_("Días que quedan"), Kind.NUMBER), Column(_("Pedir"), Kind.NUMBER),
        Column(_("Coste"), Kind.AMOUNT), Column(_("Moneda"), Kind.TEXT)],
        [(i.supplier, i.product_ref, i.product_name, i.quantity, i.daily_units, i.days_left, i.order,
          i.cost, i.currency) for i in found.items if supplier is None or i.supplier_key == supplier])
    company = session.get(Company, access.company_id)
    day = found.snapshot_date
    if format is ExportFormat.CSV:
        content = export.to_csv(table)
    else:
        content = export.to_xlsx(table, [
            (_("Empresa"), company.name),
            (_("Fecha de la foto"), f"{day:%d/%m/%Y}" if day else _("Sin foto")),
            (_("Margen (días)"), str(safety_days)), (_("Días que se quieren cubrir"), str(cover_days)),
            *((_("Cómo se calcula"), text) for text in reorder.DEFINITIONS.values())])
    name = export.file_name([company.name, table.name, str(day or "")], format.value)
    return Response(content, media_type=export.MEDIA_TYPES[format], headers={
        "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})
