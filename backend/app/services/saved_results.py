"""Resultados guardados de los análisis (D68).

Los análisis que recorren las líneas tardan más cuantos más datos hay (los segmentos,
unos segundos). La primera consulta guarda su resultado y las siguientes iguales lo
devuelven tal cual, sea cual sea el periodo o el filtro.

Un resultado solo vale con los mismos datos y el mismo código. Lo dice su huella: las
cargas confirmadas de la empresa (cuyas líneas no cambian nunca), sus fotos de existencias (D102), sus códigos unidos (D118), su zona horaria, el día en
que empieza su semana (D114) y la
versión del código de los análisis. Con otra huella, se calcula de nuevo.

Además se borran al confirmar o revertir una carga, al unir o separar códigos y al cambiar la
zona horaria: pueden
contener identificadores de clientes, que no deben sobrevivir a la carga de la que salen.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Text, cast, delete, func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import i18n
from app.models import AnalysisResult, BatchStatus, Company, ImportBatch, MergedCode, StockSnapshot
from app.services.access import CompanyAccess, Permission

logger = logging.getLogger(__name__)

# Cada periodo, filtro y página es un resultado: se quedan los últimos de cada empresa.
MAX_PER_COMPANY = 500


def get(session: Session, access: CompanyAccess, request: str,
        calculate: Callable[[], str]) -> str:
    """El resultado guardado de `request` o, si no lo hay, el de `calculate`, que se guarda.

    `request` tiene que decir todo lo que cambia el resultado: qué análisis, qué periodo,
    qué filtros… Hace commit al guardar: la sesión no debe tener cambios pendientes."""
    access.require(Permission.VIEW)
    # D119: la respuesta lleva definiciones y motivos ya escritos, así que hay una por idioma.
    # En español la clave es la de siempre.
    if i18n.language() != i18n.DEFAULT:
        request = f"{i18n.language()}|{request}"
    key = hashlib.sha256(request.encode()).hexdigest()
    before = _fingerprint(session, access.company_id)
    found = session.scalar(select(AnalysisResult.payload).where(
        AnalysisResult.company_id == access.company_id, AnalysisResult.key == key,
        AnalysisResult.fingerprint == before))
    if found is not None:
        return found
    result = calculate()
    try:
        _save(session, access.company_id, key, before, result)
    except SQLAlchemyError as exc:
        # El usuario ya tiene su respuesta; la próxima vez se calculará otra vez.
        session.rollback()
        logger.warning("Empresa %s: no se pudo guardar el resultado de un análisis: %s",
                       access.company_id, exc)
    return result


def forget(session: Session, company_id: uuid.UUID) -> None:
    """Borra los resultados de una empresa cuyos datos cambian. En la transacción que los
    cambia y sin commit: hasta que termine, nadie puede guardar uno con los datos anteriores."""
    session.execute(select(func.pg_advisory_xact_lock(_lock(company_id))))
    session.execute(delete(AnalysisResult).where(AnalysisResult.company_id == company_id))


def _save(session: Session, company_id: uuid.UUID, key: str, fingerprint: str,
          payload: str) -> None:
    session.execute(select(func.pg_advisory_xact_lock_shared(_lock(company_id))))
    # Si los datos cambiaron mientras se calculaba, puede mezclar los de antes y los de después.
    if _fingerprint(session, company_id) == fingerprint:
        values = {"fingerprint": fingerprint, "payload": payload, "created_at": func.now()}
        session.execute(insert(AnalysisResult).values(company_id=company_id, key=key, **values)
                        .on_conflict_do_update(index_elements=["company_id", "key"], set_=values))
        extra = (select(AnalysisResult.key).where(AnalysisResult.company_id == company_id)
                 .order_by(AnalysisResult.created_at.desc(), AnalysisResult.key)
                 .offset(MAX_PER_COMPANY))
        session.execute(delete(AnalysisResult).where(AnalysisResult.company_id == company_id,
                                                     AnalysisResult.key.in_(extra)))
    session.commit()


def _fingerprint(session: Session, company_id: uuid.UUID) -> str:
    # Suma de resúmenes: no depende del orden y cuesta poco aunque haya miles de uniones.
    merged = (select(func.sum(func.hashtextextended(cast(func.jsonb_build_array(
        MergedCode.kind, MergedCode.code, MergedCode.main_code), Text), 0)))
        .where(MergedCode.company_id == company_id).scalar_subquery())
    timezone, week_start, merges, batches, stock = session.execute(
        select(Company.timezone, Company.week_start, merged,
               select(func.string_agg(cast(ImportBatch.id, Text),
                                      aggregate_order_by(",", ImportBatch.id)))
               .where(ImportBatch.company_id == company_id,
                      ImportBatch.status == BatchStatus.CONFIRMED).scalar_subquery(),
               select(func.string_agg(cast(StockSnapshot.id, Text),
                                      aggregate_order_by(",", StockSnapshot.id)))
               .where(StockSnapshot.company_id == company_id).scalar_subquery())
        .where(Company.id == company_id)).one()
    return hashlib.sha256(f"{_code_version()}|{timezone}|{week_start}|{merges}|{batches}|{stock}".encode()).hexdigest()


@lru_cache
def _code_version() -> str:
    """Cambia con cualquier cambio en los cálculos o en la forma de sus respuestas."""
    root = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    for folder in ("api", "models", "schemas", "services"):
        for path in sorted((root / folder).glob("*.py")):
            digest.update(path.name.encode() + path.read_bytes())
    for path in sorted((root / "i18n").rglob("*.json")):        # Y con una traducción corregida.
        digest.update(path.relative_to(root).as_posix().encode() + path.read_bytes())
    return digest.hexdigest()


def _lock(company_id: uuid.UUID):
    return func.hashtextextended(f"analysis_results:{company_id}", 0)
