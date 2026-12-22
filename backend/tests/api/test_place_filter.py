"""El filtro por país y región en los endpoints (D67). Los cálculos: tests/db/test_place_filter.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}
EUR = {"currency": "EUR"}
MADRID = {"country": "ES", "region": "label:madrid"}

PATHS = [("indicators", {}), ("indicators/evolution", {}), ("rfm", {}), ("rfm/customers", EUR),
         ("rfm/distribution", EUR), ("segments", EUR), ("segments/customers", EUR),
         ("new-customers", {}), ("new-customers/evolution", EUR), ("products", EUR),
         ("products/summary", {}), ("products/evolution", EUR | {"product_ref": "A"}),
         ("products/comparison", EUR | {"product_ref": "A"}), ("categories", {}),
         ("categories/comparison", EUR | {"category": "none"})]


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (amount, region, code) in enumerate([("10.00", "Madrid", "ES"),
                                                  ("20.00", "Sevilla", "ES"),
                                                  ("40.00", None, "FR")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 10, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", customer_ref=f"C{row}",
                  product_ref="A", quantity=Decimal(1), currency="EUR", country_code=code,
                  region=region)
    return company


@pytest.mark.parametrize("path, extra", PATHS)
def test_every_analysis_accepts_a_region_and_changes_with_it(client, company, path, extra):
    url = f"/companies/{company.id}/{path}"
    everything = client.get(url, params=MARCH | extra)
    madrid = client.get(url, params=MARCH | extra | MADRID)

    assert everything.status_code == madrid.status_code == 200, madrid.text
    if path != "segments":          # Con tan pocos clientes no hay segmentos en ningún caso.
        assert madrid.json() != everything.json()


@pytest.mark.parametrize("path, extra", PATHS)
@pytest.mark.parametrize("place, word", [({"country": "label:"}, "país"),
                                         ({"region": "label:madrid"}, "país"),
                                         ({"country": "ES", "region": "madrid"}, "región")])
def test_a_wrong_place_is_explained(client, company, path, extra, place, word):
    response = client.get(f"/companies/{company.id}/{path}", params=MARCH | extra | place)

    assert response.status_code == 422
    assert word in response.json()["detail"]
