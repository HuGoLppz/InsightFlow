"""Aceptación de la tarea 3.6: indicadores de Online Retail completo (D1, D24).

Las cifras esperadas se calcularon directamente con el importador, sin base de
datos, al proponer las definiciones al usuario: los indicadores calculados en
PostgreSQL tienen que dar lo mismo.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.imports.persistence import save_import
from app.services.imports.profiles import load_builtin_profile
from app.services.indicators import Granularity, evolution, summary

DATASET = Path(__file__).resolve().parents[2] / "sample-data" / "raw" / "Online Retail.xlsx"

pytestmark = [
    pytest.mark.db,
    pytest.mark.dataset,
    pytest.mark.skipif(not DATASET.exists(), reason=f"no se encuentra {DATASET}"),
]

# Todo el dataset: del 01/12/2010 al 09/12/2011.
WHOLE = {"date_from": date(2010, 12, 1), "date_to": date(2011, 12, 31)}


def test_online_retail_indicators_match_the_figures_agreed_with_the_user(
        db, make_company, access_to, tmp_path):
    access = access_to(make_company("Online Retail"))
    save_import(db, access=access, path=DATASET, profile=load_builtin_profile("online_retail"),
                storage_dir=tmp_path / "storage")

    (gbp,) = summary(db, access=access, **WHOLE).current.by_currency

    assert gbp.currency == "GBP"
    assert gbp.net_sales.value == Decimal("9787012.6630")
    assert gbp.orders.value == 19_776
    assert gbp.units.value == Decimal("5318951")
    assert gbp.average_order_value.value == Decimal("494.89")

    (series,) = evolution(db, access=access, granularity=Granularity.MONTH, **WHOLE)
    assert len(series.points) == 13
    assert sum(amount for _, amount in series.points) == gbp.net_sales.value
