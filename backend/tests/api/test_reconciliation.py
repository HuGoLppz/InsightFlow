"""Cuadrar con tu programa (D91).

Los importes se calculan a mano. Marzo de 2026, en euros, con importes sin impuestos (21 %):

    línea        importe   impuesto   descuento ya restado
    venta A       100,00      21,00
    venta B        50,00      10,50        10,00
    devolución    −20,00      −4,20
    anulación     −30,00      −6,30
    descuento      −5,00      −1,05
    envío           8,00       1,68
    comisión       −3,00    (no se sabe)

    Ventas netas = 100 + 50 − 20 − 30 − 5 = 95,00
"""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.models import BatchStatus, ImportIssue, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-31", "currency": "EUR"}
LINES = [
    (LineType.SALE, "100", "21", None), (LineType.SALE, "50", "10.50", "10"),
    (LineType.RETURN, "-20", "-4.20", None), (LineType.CANCELLATION, "-30", "-6.30", None),
    (LineType.DISCOUNT, "-5", "-1.05", None), (LineType.SHIPPING, "8", "1.68", None),
    (LineType.FEE, "-3", None, None),
]


def at(day: int, hour: int = 12, month: int = 3) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=timezone.utc)


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def load(db, company, make_batch, make_line):
    """Una carga con sus líneas: (tipo, importe, impuesto, descuento[, otros campos])."""
    counter = []

    def make(lines, *, status=BatchStatus.CONFIRMED, tax_mode="excluded", name="ventas.csv"):
        counter.append(1)
        batch = make_batch(company, content=f"{len(counter)}".encode())
        batch.status, batch.source_filename = status, name
        batch.profile_snapshot = {"name": "Perfil", "tax_mode": tax_mode}
        if status is BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime(2026, 4, len(counter), tzinfo=timezone.utc)
        for row, (line_type, amount, tax, discount, *extra) in enumerate(lines, start=2):
            values = {"transaction_date": at(row + 3), "document_id": f"{len(counter)}-{row}",
                      "currency": "EUR"} | (extra[0] if extra else {})
            make_line(batch, row, line_type=line_type, amount=Decimal(amount),
                      tax_amount=None if tax is None else Decimal(tax),
                      discount_amount=None if discount is None else Decimal(discount), **values)
        db.commit()
        return batch
    return make


def ask(client, company, total, *, tax=False, shipping=False, after_returns=True,
        after_discounts=True, other=False, **params):
    response = client.get(f"/companies/{company.id}/reconciliation", params=PERIOD | params | {
        "total": total, "includes_tax": tax, "includes_shipping": shipping,
        "after_returns": after_returns, "after_discounts": after_discounts, "includes_other": other})
    assert response.status_code == 200, response.text
    return response.json()


def money(value):
    return None if value is None else Decimal(value)


def reasons(answer) -> dict:
    return {r["key"]: money(r["amount"]) for r in answer["reasons"]}


def check(answer, key) -> dict:
    return next((c for c in answer["checks"] if c["key"] == key), None)


def test_case_1_a_total_with_taxes_and_shipping_matches_to_the_cent(client, company, load):
    load(LINES)

    answer = ask(client, company, "124.63", tax=True, shipping=True)

    # Impuestos: 21 + 10,50 − 4,20 − 6,30 − 1,05 + 1,68 = 21,63.
    assert money(answer["net_sales"]) == Decimal("95")
    assert reasons(answer) == {"shipping": Decimal("8"), "tax": Decimal("21.63")}
    assert money(answer["difference"]) == Decimal("29.63")
    assert money(answer["unexplained"]) == 0 and answer["matches"]


def test_case_2_before_returns_and_what_is_left_stays_apart(client, company, load):
    load(LINES)

    answer = ask(client, company, "150", after_returns=False)

    # Sin restar devoluciones: 100 + 50 − 5 = 145. Sobran 5 que nada explica.
    assert reasons(answer) == {"returns": Decimal("50")}
    assert money(answer["expected"]) == Decimal("145")
    assert money(answer["unexplained"]) == Decimal("5") and not answer["matches"]


def test_case_3_before_discounts_with_a_negative_gap(client, company, load):
    load(LINES)

    answer = ask(client, company, "100", after_discounts=False)

    # Descuentos: la línea de 5 y los 10 de la venta B. 95 + 15 = 110; faltan 10.
    assert reasons(answer) == {"discounts": Decimal("15")}
    assert money(answer["difference"]) == Decimal("5")
    assert money(answer["unexplained"]) == Decimal("-10")


def test_case_4_taxes_of_a_total_before_returns(client, company, load):
    load(LINES)

    answer = ask(client, company, "185.13", tax=True, shipping=True, after_returns=False)

    # Impuestos sin las devueltas: 21 + 10,50 − 1,05 + 1,68 = 32,13. (100+50−5+8) × 1,21.
    assert reasons(answer) == {"returns": Decimal("50"), "shipping": Decimal("8"),
                               "tax": Decimal("32.13")}
    assert money(answer["unexplained"]) == 0


def test_case_5_what_cannot_be_known_is_counted_and_not_invented(client, company, load):
    load(LINES)

    answer = ask(client, company, "127.68", tax=True, shipping=True, after_discounts=False, other=True)

    # El descuento de B está sin impuestos y el total los lleva: no hay cifra exacta.
    # La comisión no trae impuesto. 95 + 5 + 8 − 3 + (21 + 10,50 − 4,20 − 6,30 + 1,68).
    assert reasons(answer) == {"discounts": Decimal("5"), "shipping": Decimal("8"),
                               "other": Decimal("-3"), "tax": Decimal("22.68")}
    unknown = {r["key"]: r["unknown_lines"] for r in answer["reasons"]}
    assert unknown["discounts"] == 1 and unknown["tax"] == 1
    assert money(answer["unexplained"]) == 0


def test_with_taxes_inside_the_file_the_discount_includes_them(client, company, load):
    load([(LineType.SALE, "100", "21", "12.10")], tax_mode="included")

    answer = ask(client, company, "133.10", tax=True, after_discounts=False)

    assert reasons(answer) == {"discounts": Decimal("12.10"), "tax": Decimal("21")}
    assert answer["matches"]


def test_unknown_taxes_give_no_figure(client, company, load):
    load([(LineType.SALE, "100", None, None)], tax_mode="unknown")

    answer = ask(client, company, "121", tax=True)

    assert answer["reasons"][0] | {"amount": None, "unknown_lines": 1} == answer["reasons"][0]
    assert money(answer["unexplained"]) == Decimal("21")


def test_what_is_left_out_is_shown_but_never_shared_out(client, company, load):
    load(LINES)

    answer = ask(client, company, "95")

    assert money(check(answer, "left_out")["amount"]) == Decimal("-3")
    assert answer["matches"]


def test_possible_duplicates_inside_a_file_and_between_files(client, db, company, load):
    sale = (LineType.SALE, "10", "0", None, {"transaction_date": at(5), "document_id": "T-1"})
    first = load([sale, sale], name="uno.csv")
    db.add(ImportIssue(company_id=company.id, import_batch_id=first.id, level="warning",
                       code="possible_duplicate", message="x", source_row_number=3))
    db.commit()
    load([sale], name="dos.csv")

    answer = ask(client, company, "10")

    duplicates = check(answer, "duplicates")
    # Sobran la segunda fila de uno.csv y la de dos.csv: 20 de los 30 contados.
    assert duplicates["lines"] == 2 and money(duplicates["amount"]) == Decimal("20")
    assert {b["source_filename"] for b in duplicates["batches"]} == {"uno.csv", "dos.csv"}
    assert money(answer["unexplained"]) == Decimal("-20")


def test_pending_uploads_and_rows_with_errors(client, db, company, load):
    confirmed = load(LINES)
    pending = load([(LineType.SALE, "40", "8.40", None)], status=BatchStatus.PENDING_REVIEW,
                   name="pendiente.csv")
    for row, field in ((20, "amount"), (20, "transaction_date"), (21, "amount")):
        db.add(ImportIssue(company_id=company.id, import_batch_id=confirmed.id, level="error",
                           code="x", message="x", source_row_number=row, field=field))
    db.commit()

    answer = ask(client, company, "135", tax=False)

    assert money(answer["net_sales"]) == Decimal("95")
    waiting = check(answer, "pending")
    assert money(waiting["amount"]) == Decimal("40") and waiting["batches"][0]["batch_id"] == str(pending.id)
    errors = check(answer, "errors")
    assert errors["lines"] == 2 and errors["amount"] is None
    assert money(answer["unexplained"]) == Decimal("40")


def test_says_when_the_gap_is_exactly_the_last_day(client, company, load):
    load([(LineType.SALE, "30", "0", None, {"transaction_date": at(2)}),
          (LineType.SALE, "7.25", "0", None, {"transaction_date": at(31, 10)})])

    answer = ask(client, company, "30")

    assert any("31/03/2026" in hint and "último día" in hint for hint in answer["hints"])


def test_days_are_those_of_the_company_and_the_next_one_is_looked_at(client, company, load):
    company.timezone = "Europe/Madrid"
    # Las 22:30 UTC del 31 de marzo ya son el 1 de abril en Madrid.
    load([(LineType.SALE, "30", "0", None, {"transaction_date": at(2)}),
          (LineType.SALE, "12", "0", None, {"transaction_date": at(31, 22)})])

    answer = ask(client, company, "42")

    assert money(answer["net_sales"]) == Decimal("30")
    assert any("01/04/2026" in hint for hint in answer["hints"])


def test_another_currency_is_never_mixed_in(client, company, load):
    load([(LineType.SALE, "30", "0", None), (LineType.SALE, "99", "0", None, {"currency": "GBP"})])

    assert ask(client, company, "30")["matches"]


@pytest.mark.parametrize("params", [{"total": "abc"}, {"total": "NaN"}, {"currency": "euros"},
                                    {"date_to": "2026-02-01"}])
def test_bad_requests_are_rejected(client, company, params):
    response = client.get(f"/companies/{company.id}/reconciliation",
                          params=PERIOD | {"total": "1"} | params)

    assert response.status_code == 422, response.text


def test_nothing_is_stored(client, db, company, load):
    load(LINES)
    before = db.execute(text("SELECT count(*) FROM analysis_results")).scalar()

    ask(client, company, "95")

    assert db.execute(text("SELECT count(*) FROM analysis_results")).scalar() == before
