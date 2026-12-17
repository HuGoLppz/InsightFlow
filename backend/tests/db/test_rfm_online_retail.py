"""Aceptación del RFM con Online Retail completo (D28 y D29).

Las cifras esperadas se calcularon en Python puro con las líneas del importador,
sin base de datos, siguiendo D28 al pie de la letra: el cálculo en PostgreSQL
tiene que dar lo mismo. La empresa del test está en Europe/Madrid, la zona por
defecto, así que los días se cuentan en esa zona.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.imports.persistence import save_import
from app.services.imports.profiles import load_builtin_profile
from app.services.rfm import customers, summary

DATASET = Path(__file__).resolve().parents[2] / "sample-data" / "raw" / "Online Retail.xlsx"

pytestmark = [
    pytest.mark.db,
    pytest.mark.dataset,
    pytest.mark.skipif(not DATASET.exists(), reason=f"no se encuentra {DATASET}"),
]

# Los 12 meses que terminan en la última venta: el periodo con el que abrirá la pantalla.
YEAR = {"date_from": date(2010, 12, 10), "date_to": date(2011, 12, 9)}


def test_online_retail_rfm_matches_the_figures_computed_without_database(
        db, make_company, access_to, tmp_path):
    access = access_to(make_company("Online Retail"))
    save_import(db, access=access, path=DATASET, profile=load_builtin_profile("online_retail"),
                storage=tmp_path / "storage")

    (gbp,) = summary(db, access=access, **YEAR).by_currency

    assert (gbp.currency, gbp.available) == ("GBP", True)
    assert gbp.customers == 4_245
    assert (gbp.excluded_without_sale, gbp.excluded_without_positive_value) == (24, 17)
    assert gbp.lines_without_customer == 124_078
    assert gbp.net_sales_without_customer == Decimal("1406562.47")
    # Cobertura (D29): 7.978.691,593 de 9.385.254,063 GBP y 390.248 de 514.326 líneas.
    assert (gbp.net_sales_with_customer_pct, gbp.lines_with_customer_pct) == (
        Decimal("85.0"), Decimal("75.9"))
    assert gbp.coverage_warning is None
    assert [g.customers for g in gbp.recency] == [850, 848, 883, 842, 822]
    assert [g.customers for g in gbp.frequency] == [1_499, 797, 504, 623, 822]
    assert [g.customers for g in gbp.monetary] == [849, 849, 849, 849, 849]

    first, second = customers(db, access=access, currency="GBP", limit=2, **YEAR).items
    assert (first.customer_ref, first.last_purchase, first.recency_days, first.frequency,
            first.monetary, first.r_score, first.f_score, first.m_score) == (
        "12347", date(2011, 12, 7), 2, 6, Decimal("3598.21"), 5, 5, 5)
    assert (second.customer_ref, second.recency_days, second.frequency, second.monetary,
            second.r_score, second.f_score, second.m_score) == (
        "12348", 75, 4, Decimal("1437.24"), 2, 4, 4)
