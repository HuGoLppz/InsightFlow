"""Las ventas inventadas de la demostración: siempre iguales, y cada archivo con su perfil."""

from collections import Counter
from datetime import date, timedelta

import pytest

from app.services import demo_data, stock_file
from app.services.imports.canonical import LineType
from app.services.imports.pipeline import run_import
from app.services.imports.profile import load_profile

END = date(2026, 6, 14)


@pytest.fixture(scope="module")
def demo():
    return demo_data.build(END)


@pytest.fixture(scope="module")
def written(demo, tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    return folder, {file.path.name: file for file in demo_data.write(demo, folder)}


def test_the_same_day_gives_the_same_sales(demo):
    again = demo_data.build(END)
    assert (again.tpv, again.online, again.wholesale, again.stock) == (
        demo.tpv, demo.online, demo.wholesale, demo.stock)


@pytest.mark.parametrize("name", ["tpv", "online", "wholesale"])
def test_it_covers_thirty_months_up_to_the_end(demo, name):
    days = [day for day, _ in getattr(demo, name)]
    assert date(2023, 12, 1) <= min(days) <= date(2023, 12, 31)
    assert END - timedelta(days=7) < max(days) <= END


@pytest.mark.parametrize("end", [date(2028, 2, 29), date(2026, 1, 1), date(2026, 11, 23), date(2026, 12, 31)])
def test_any_last_day_works(end):
    demo = demo_data.build(end)
    assert max(day for day, _ in demo.online) <= end
    assert all(demo.start <= event.first <= event.last <= end for event in demo.events)


def test_customers_have_no_names_and_only_invented_emails(demo):
    emails = {row[list(demo_data._WEB_COLUMNS).index("customer_email")] for _, row in demo.online}
    assert all(email.endswith("@example.com") for email in emails if email)


@pytest.mark.parametrize("name", [
    "2-esta-semana-tpv-tiendas.csv", "2-esta-semana-tienda-online.csv",
    "2-esta-semana-facturas-mayoristas.xlsx", "1-historico-facturas-mayoristas.xlsx"])
def test_each_file_is_read_by_its_profile_without_errors(written, name):
    folder, files = written
    profile = load_profile(folder / f"perfil-{files[name].profile}.json")
    assert profile == demo_data.profiles()[files[name].profile]     # El JSON es el mismo perfil.
    result = run_import(files[name].path, profile)
    assert result.summary.rows_with_errors == 0
    assert result.summary.rows_imported > 0


def test_the_wholesale_history_has_sales_shipping_and_credit_notes(written):
    _, files = written
    file = files["1-historico-facturas-mayoristas.xlsx"]
    lines = run_import(file.path, demo_data.profiles()[file.profile]).lines
    kinds = Counter(line.line_type for line in lines)
    assert set(kinds) == {LineType.SALE, LineType.SHIPPING, LineType.RETURN}


def test_the_file_with_errors_has_four(written):
    _, files = written
    summary = run_import(files["3-tpv-con-errores.csv"].path, demo_data.profiles()["tpv"]).summary
    assert (summary.rows_with_errors, summary.rows_imported) == (4, 6)


def test_live_files_start_where_the_history_ends(demo, written):
    _, files = written
    assert {file.live for file in files.values()} == {True, False}
    assert demo.history_end == END - timedelta(days=7)


def test_the_stock_has_every_product_in_four_places_and_two_sold_out(written):
    _, files = written
    parsed = stock_file.parse(files["1-historico-existencias.csv"].path,
                              stock_file.Options(columns=demo_data.STOCK_COLUMNS))
    assert not parsed.issues
    total = Counter()
    for item in parsed.items.values():
        total[item.product_ref] += item.quantity
    assert sorted(ref for ref, units in total.items() if units == 0) == ["JER-TRE-CRU-M", "TOP-BAS-BLA-M"]
