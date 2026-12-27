"""Formato de los clientes y productos repetidos en la API (D118)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models import CodeKind
from app.services.matches import Reason

# Tal cual venga en el archivo, también con espacios: así se distingue de otro parecido.
Code = Annotated[str, StringConstraints(min_length=1, max_length=1000)]


class MergeIn(BaseModel):
    kind: CodeKind
    code: Code              # Pasa a contar como `main_code`.
    main_code: Code


class DismissalIn(BaseModel):
    kind: CodeKind
    code: Code
    other_code: Code


class MergeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: CodeKind
    code: str
    name: str | None        # Solo en los productos.
    main_code: str
    main_name: str | None
    created_at: datetime
    user_name: str | None


class MergePage(BaseModel):
    items: list[MergeOut]
    next_cursor: str | None


class GroupCodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str | None


class MergeGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    main_code: str
    codes: list[GroupCodeOut]       # Los unidos a él; vacía si no reúne ninguno.


class CandidateSalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal
    orders: int


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str | None
    sales: list[CandidateSalesOut]
    first_sale: date | None
    last_sale: date | None


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reason: Reason
    main: CandidateOut
    other: CandidateOut


class MatchesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[MatchOut]
    more: bool              # Hay más de las que se enseñan.
    complete: bool          # Se ha podido mirar todo el catálogo.
