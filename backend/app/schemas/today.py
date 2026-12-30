"""Formato de lo que solo usa la pantalla «Hoy» (D131). Los importes van como texto."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.alerts import AlertOut
from app.schemas.compare import OtherPeriodOut


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MoversStoreOut(_Out):
    key: str
    name: str | None                # None: ventas sin tienda.


class MoversCellOut(_Out):
    net_sales: Decimal
    previous: Decimal | None        # None: no hay otro periodo.
    change: Decimal | None          # Ahora menos antes; None si no hay otro periodo.
    change_pct: Decimal | None      # None si antes eran 0 o negativas.
    level: int | None               # De −3 (mucho menos) a 3 (mucho más).


class MoversRowOut(_Out):
    key: str                        # La clave de la categoría o el código del producto.
    name: str | None
    cells: list[MoversCellOut]      # Todas las tiendas y después cada una, como en `stores`.


class CurrencyMoversOut(_Out):
    currency: str
    rows_are: Literal["category", "product"]
    stores: list[MoversStoreOut]    # Vacía si no hay más que una.
    rows: list[MoversRowOut]
    more_rows: int
    more_stores: int


class MoversOut(_Out):
    date_from: date
    date_to: date
    comparison: OtherPeriodOut | None
    by_currency: list[CurrencyMoversOut]
    definitions: dict[str, str]


class PacePointOut(_Out):
    day: date
    previous_day: date | None
    net_sales: Decimal | None       # Acumuladas; None si ese día aún no tiene datos.
    previous: Decimal | None


class CurrencyPaceOut(_Out):
    currency: str
    points: list[PacePointOut]
    difference: Decimal | None      # El último día con datos, frente al mismo del otro periodo.
    since: date | None              # Desde qué día va siempre por encima, o siempre por debajo.
    target: Decimal | None


class PaceOut(_Out):
    whole_month: bool               # Enseña el mes entero, también los días que faltan.
    comparison: OtherPeriodOut | None
    by_currency: list[CurrencyPaceOut]
    definitions: dict[str, str]


class AttentionItemOut(_Out):
    kind: Literal["alert", "stock", "lapsing", "declining", "stopping"]
    count: int
    alert: AlertOut | None = None   # El aviso más reciente; `count` dice cuántos hay.
    coverage_days: int | None = None


class AttentionOut(_Out):
    currency: str | None            # En la que se cuentan clientes y productos.
    items: list[AttentionItemOut]
