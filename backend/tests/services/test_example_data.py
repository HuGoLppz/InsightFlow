"""Las ventas inventadas de la empresa de ejemplo (D92): siempre iguales y dentro de lo pedido."""

import csv
import io
import re
from datetime import date

from app.services import example_data

END = date(2026, 6, 14)


def rows():
    return list(csv.DictReader(io.StringIO(example_data.build_csv(END))))


def test_the_same_day_gives_the_same_file():
    assert example_data.build_csv(END) == example_data.build_csv(END)


def test_it_covers_fourteen_months_up_to_the_end():
    days = sorted(row["Fecha"][:10] for row in rows())
    assert days[0] == "2025-04-15"          # 14 meses hasta el 14-06-2026, incluido.
    assert days[-1] == "2026-06-14"


def test_it_has_the_size_and_variety_that_was_asked_for():
    data = rows()
    assert 4000 <= len(data) <= 7000
    assert 25 <= len({r["Código"] for r in data}) <= 40
    assert {r["Moneda"] for r in data} == {"EUR"}
    assert 3 <= len({r["País"] for r in data}) <= 4
    assert len({r["Tienda"] for r in data}) == 3      # Dos tiendas y la venta online.
    assert len({r["Canal"] for r in data}) == 2
    customers = {r["Cliente"] for r in data if r["Cliente"]}
    assert 300 <= len(customers) <= 500
    assert all(re.fullmatch(r"C-\d{4}", code) for code in customers)     # Sin nombres ni correos.
    with_cost = sum(1 for r in data if r["Coste"])
    assert 0.6 < with_cost / len(data) < 0.95


def test_the_end_of_february_in_a_leap_year_is_not_a_problem():
    assert example_data.build_csv(date(2028, 2, 29))
