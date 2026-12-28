"""Crea «Lindera Moda (demo)» con los datos de demo_data.py: la empresa, su equipo, los tres
perfiles, el histórico importado y confirmado, las existencias, los objetivos, las notas, las
vistas guardadas y un cliente repetido ya unido.

Todo pasa por los mismos servicios que usa la aplicación, así que las cargas, su procedencia y
el registro de actividad son de verdad. Lo «de esta semana» se queda sin importar.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models import (BatchStatus, CodeKind, Company, CompanyMembership, ImportBatch, Role, SalesLine, TargetScope,
                        User, ViewScreen)
from app.services import (activity, auth, companies, company_deletion, demo_data, merges, notes, profiles, saved_views, stock,
                          stock_file, targets)
from app.services.access import CompanyAccess
from app.services.activity import Action
from app.services.imports import queue
from app.services.indicators import NET_SALES_TYPES
from app.services.sales import counted_sales_lines
from app.services.storage import Storage

COMPANY_NAME = "Lindera Moda (demo)"
# Una persona de cada rol. El dominio .example no existe: nadie puede recibir un correo suyo.
TEAM = (("propiedad@lindera.example", "Irene Solano", Role.OWNER),
        ("administracion@lindera.example", "Marcos Vidal", Role.ADMIN),
        ("analisis@lindera.example", "Nora Prats", Role.ANALYST),
        ("tienda@lindera.example", "Óscar Leiva", Role.READER))
GROWTH = Decimal("1.08")            # El objetivo de cada mes: lo del año anterior y un 8 % más.
FIRST_YEAR_CUT = Decimal("0.95")    # Donde no hay año anterior: algo menos de lo que se vendió.

_VIEWS = (
    ("Rebajas y cupones del año", ViewScreen.RETURNS, {"periodo": "last12m", "ver": "promociones"}),
    ("Modelos frente al año pasado", ViewScreen.PRODUCTS,
     {"periodo": "last3m", "ver": "modelos", "comparar": "anual"}),
    ("Tienda de Barcelona", ViewScreen.PANEL, {"periodo": "last3m", "tienda": "label:lindera barcelona"}),
    ("Ventas y margen por tienda y mes", ViewScreen.REPORT,
     {"periodo": "last12m", "agrupar": "month,store", "columnas": "net_sales,orders,margin,margin_pct"}),
    ("Vendedores frente al año pasado", ViewScreen.REPORT,
     {"periodo": "last3m", "agrupar": "seller", "columnas": "net_sales,orders,average_order_value",
      "comparar": "anual"}))


class AlreadyThere(Exception):
    """La persona ya tiene una empresa de demostración con ese nombre."""


@dataclass(frozen=True, slots=True)
class Seeded:
    company_id: uuid.UUID
    imported: list[tuple[str, int, int]]       # Archivo, líneas y filas con error.


def exists(session: Session, user_id: uuid.UUID) -> bool:
    return session.scalar(
        select(Company.id).join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id, Company.name == COMPANY_NAME,
               Company.delete_after.is_(None)).limit(1)) is not None


def seed(session: Session, *, user_id: uuid.UUID, password: str, demo: demo_data.Demo,
         files: list[demo_data.DemoFile], storage: Storage | Path,
         say: Callable[[str], None] = lambda _text: None) -> Seeded:
    """Crea la empresa de `user_id` con todo dentro. El equipo entra con `password`; a quien ya
    exista no se le cambia. Hace commit en cada paso."""
    if exists(session, user_id):
        raise AlreadyThere
    company = companies.add_company(session, user_id=user_id, name=COMPANY_NAME, timezone=demo_data.TIMEZONE)
    company_id = company.id
    activity.record(session, company_id=company_id, user_id=user_id, action=Action.COMPANY_CREATED,
                    target=COMPANY_NAME)
    session.commit()
    try:
        return _fill(session, company_id=company_id, user_id=user_id, password=password, demo=demo,
                     files=files, storage=storage, say=say)
    except BaseException:           # A medias no sirve, y no dejaría volver a intentarlo.
        session.rollback()
        session.get(Company, company_id).delete_after = datetime.now(timezone.utc)
        session.commit()
        company_deletion.purge_company(session, company_id=company_id, storage=storage)
        raise


def _fill(session: Session, *, company_id: uuid.UUID, user_id: uuid.UUID, password: str,
          demo: demo_data.Demo, files: list[demo_data.DemoFile], storage: Storage | Path,
          say: Callable[[str], None]) -> Seeded:
    _add_team(session, company_id, password)
    access = CompanyAccess(company_id=company_id, user_id=user_id, role=Role.OWNER)

    definitions = demo_data.profiles()
    rows = {key: profiles.create_profile(session, access=access, profile=profile).id
            for key, profile in definitions.items()}
    imported = []
    for file in files:
        if file.live or file.profile is None:
            continue
        say(f"Importando {file.path.name}…")
        batch = queue.enqueue_import(
            session, access=access, path=file.path, profile=definitions[file.profile],
            profile_id=rows[file.profile], storage=storage, original_filename=file.path.name, start=True)
        batch_id = batch.id
        status = queue.process_batch(session, queue.ClaimedBatch(batch_id, 1), storage=storage)
        if status is not BatchStatus.PENDING_REVIEW:
            raise RuntimeError(f"no se pudo importar {file.path.name}: {status}")
        queue.confirm_batch(session, access=access, batch_id=batch_id)
        summary = session.get(ImportBatch, batch_id, populate_existing=True).summary or {}
        imported.append((file.path.name, summary["rows_imported"], summary["rows_with_errors"]))

    say("Existencias, objetivos, notas y vistas…")
    options = stock_file.Options(columns=demo_data.STOCK_COLUMNS)
    for file in files:
        if file.profile is None and not file.live:
            stock.save(session, access=access, filename=file.path.name, snapshot_date=demo.history_end,
                       currency=demo_data.CURRENCY, options=options, parsed=stock_file.parse(file.path, options))
    _add_targets(session, access, demo.end)
    for event in demo.events:
        notes.create(session, access=access, date_from=event.first, date_to=event.last, text=event.text)
    for name, screen, params in _VIEWS:
        saved_views.create(session, access=access, name=name, screen=screen, params=params, shared=True)
    # Uno ya unido; los otros dos repetidos quedan para enseñar cómo se unen.
    merges.merge(session, access=access, kind=CodeKind.CUSTOMER, code="t-0042", main="T-0042")
    session.commit()
    return Seeded(company_id, imported)


def _add_team(session: Session, company_id: uuid.UUID, password: str) -> None:
    for email, name, role in TEAM:
        user_id = session.scalar(select(User.id).where(User.email == email))
        if user_id is None:
            user_id = auth.create_user(session, email=email, display_name=name, password=password).id
        session.add(CompanyMembership(company_id=company_id, user_id=user_id, role=role))
    session.commit()


def _add_targets(session: Session, access: CompanyAccess, end: date) -> None:
    """Los del año del último día, el anterior y el siguiente, para la empresa, las tiendas y sus
    vendedores: lo del mismo mes del año anterior y un 8 % más."""
    month = cast(func.date_trunc("month", func.timezone(demo_data.TIMEZONE, SalesLine.transaction_date)), Date)
    lines = counted_sales_lines(access).where(SalesLine.line_type.in_(NET_SALES_TYPES))
    sold: dict[tuple, dict[date, Decimal]] = defaultdict(dict)
    for scope, column in ((TargetScope.COMPANY, None), (TargetScope.STORE, SalesLine.store),
                          (TargetScope.SELLER, SalesLine.seller)):
        columns = [month] if column is None else [month, column]
        for first, *name, amount in session.execute(
                lines.with_only_columns(*columns, func.sum(SalesLine.amount)).group_by(*columns)):
            if column is not None and name[0] is None:
                continue
            key = stock_file.store_key(name[0]) if name else None
            sold[scope, key][first] = amount
    for (scope, key), amounts in sold.items():
        for year in (end.year - 1, end.year, end.year + 1):
            goals = [_goal(amounts, date(year, number, 1)) for number in range(1, 13)]
            if any(goals):
                targets.save_year(session, access=access, year=year, currency=demo_data.CURRENCY,
                                  amounts=goals, scope=scope, key=key)


def _goal(amounts: dict[date, Decimal], month: date) -> Decimal | None:
    before = amounts.get(month.replace(year=month.year - 1))
    goal = before * GROWTH if before else (amounts.get(month) or Decimal(0)) * FIRST_YEAR_CUT
    rounded = (goal / 100).quantize(Decimal(1), ROUND_HALF_UP) * 100
    return rounded if rounded > 0 else None
