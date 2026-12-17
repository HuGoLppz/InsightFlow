"""Lectura de los clientes del RFM para segmentarlos (tarea 5.3, D30)."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus
from app.services.imports.canonical import LineType
from app.services.segmentation import load_customers

pytestmark = pytest.mark.db


def test_all_customers_of_the_rfm_are_read_across_pages(db, make_company, access_to, make_batch,
                                                        make_line):
    company = make_company("Tienda Centro")
    access = access_to(company)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, customer in enumerate(["C-5", "C-3", "C-1", "C-4", "C-2"], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, row, 12, tzinfo=timezone.utc),
                  amount=Decimal("10.00"), document_id=f"F-{row}", customer_ref=customer,
                  line_type=LineType.SALE, currency="EUR")
    make_line(batch, row=9, transaction_date=datetime(2026, 3, 9, 12, tzinfo=timezone.utc),
              amount=Decimal("10.00"), document_id="F-9", customer_ref="EN-USD", currency="USD")

    customers = load_customers(db, access=access, currency="EUR", date_from=date(2026, 3, 1),
                               date_to=date(2026, 3, 31), page_size=2)

    assert [c.customer_ref for c in customers] == ["C-1", "C-2", "C-3", "C-4", "C-5"]
