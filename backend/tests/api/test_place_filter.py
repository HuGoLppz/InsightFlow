"""El filtro por lugar, tienda, canal y vendedor en los endpoints (D67 y D80). Los cálculos: tests/db/test_place_filter.py."""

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
         ("categories/comparison", EUR | {"category": "none"}), ("returns", {}),
         ("models", {}), ("models/detail", EUR | {"model": "label:taza"}),
         ("returns/evolution", EUR), ("cohorts", EUR), ("origins", {"dimension": "channel"})]
ORIGINS = [{"store": "label:centro"}, {"channel": "label:web"}, {"seller": "label:ana"},
           {"supplier": "label:loza"}, {"brand": "label:arena"},
           {"payment_method": "label:tarjeta"},
           {"country": "ES", "region": "label:madrid", "store": "label:centro",
            "channel": "label:web", "seller": "label:ana"}]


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
                  product_ref="A", product_model="Taza", quantity=Decimal(1), currency="EUR", country_code=code,
                  region=region)
    # Lo único con tienda, canal, vendedor, proveedor, marca y pago: la segunda compra de C2.
    make_line(batch, row=5, transaction_date=datetime(2026, 3, 11, 12, tzinfo=timezone.utc),
              amount=Decimal("5.00"), document_id="F-5", customer_ref="C2", product_ref="A", product_model="Taza",
              quantity=Decimal(1), currency="EUR", country_code="ES", region="Madrid",
              store="Centro", channel="Web", seller="Ana", supplier="Loza", brand="Arena",
              payment_method="Tarjeta")
    return company


@pytest.mark.parametrize("path, extra", PATHS)
def test_every_analysis_accepts_a_region_and_changes_with_it(client, company, path, extra):
    url = f"/companies/{company.id}/{path}"
    everything = client.get(url, params=MARCH | extra)
    madrid = client.get(url, params=MARCH | extra | MADRID)

    assert everything.status_code == madrid.status_code == 200, madrid.text
    if path != "segments":          # Con tan pocos clientes no hay segmentos en ningún caso.
        assert madrid.json() != everything.json()


@pytest.mark.parametrize("path, extra", [
    *PATHS, ("customers/detail", EUR | {"customer": "C2"}),
    ("customers/products", EUR | {"customer": "C2"})])
def test_every_analysis_accepts_every_dimension(client, company, path, extra):
    url = f"/companies/{company.id}/{path}"
    everything = client.get(url, params=MARCH | extra)
    assert everything.status_code == 200, everything.text

    for origin in ORIGINS:
        filtered = client.get(url, params=MARCH | extra | origin)
        assert filtered.status_code == 200, filtered.text
        if path != "segments":
            assert filtered.json() != everything.json(), origin
    for origin, word in [({"store": "centro"}, "tienda"), ({"channel": "label:"}, "canal"),
                         ({"seller": ""}, "vendedor"), ({"supplier": "loza"}, "proveedor"),
                         ({"brand": "label:"}, "marca"),
                         ({"payment_method": "tarjeta"}, "forma de pago")]:
        wrong = client.get(url, params=MARCH | extra | origin)
        assert (wrong.status_code, word in wrong.json()["detail"]) == (422, True), origin


@pytest.mark.parametrize("path, extra", PATHS)
@pytest.mark.parametrize("place, word", [({"country": "label:"}, "país"),
                                         ({"region": "label:madrid"}, "país"),
                                         ({"country": "ES", "region": "madrid"}, "región")])
def test_a_wrong_place_is_explained(client, company, path, extra, place, word):
    response = client.get(f"/companies/{company.id}/{path}", params=MARCH | extra | place)

    assert response.status_code == 422
    assert word in response.json()["detail"]
