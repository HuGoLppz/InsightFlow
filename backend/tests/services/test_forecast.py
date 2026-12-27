"""La cuenta de la estimación (D112), sin base de datos. Los esperados, a mano."""

from decimal import Decimal

from app.services import forecast


def months(*values):
    return [Decimal(v) for v in values]


def test_same_month_of_the_year_before_times_the_recent_growth():
    # 12 meses de 100 y 12 de 110: crecimiento +10 %, y cada mes previsto es 110 × 1,1.
    result = forecast.project(months(*[100] * 12, *[110] * 12))

    assert result.growth_pct == Decimal("10.0")
    assert [m.estimate for m in result.months] == [Decimal("121.00")] * 3


def test_the_interval_comes_from_the_errors_it_would_have_made():
    # Con datos hasta los meses 12, 13 y 14 no había crecimiento que medir: 9 estimaciones de
    # 100 frente a 110 (10 % de error sobre lo estimado). Las otras 24 aciertan. El 80 % de
    # 33 es la 27.ª más pequeña: 10 %. La mediana, 0.
    result = forecast.project(months(*[100] * 12, *[110] * 12))

    assert result.past_estimates == 33
    assert result.margin_pct == Decimal("10.0")
    assert result.typical_error_pct == Decimal("0.0")
    assert (result.months[0].low, result.months[0].high) == (Decimal("108.90"), Decimal("133.10"))


def test_it_keeps_the_season():
    year = [50, 50, 60, 60, 70, 70, 80, 80, 90, 90, 100, 300]
    result = forecast.project(months(*year, *year))

    assert [m.estimate for m in result.months] == months("50.00", "50.00", "60.00")
    assert result.margin_pct == 0


def test_the_growth_is_limited():
    result = forecast.project(months(*[100] * 12, *[400] * 12))

    assert result.growth_pct == Decimal("50.0")
    assert result.months[0].estimate == Decimal("600.00")
    assert any("limita" in note for note in result.notes)


def test_zero_and_negative_months_do_not_break_and_are_told():
    result = forecast.project(months(*[0] * 12, -50, *[100] * 11))

    assert result.growth_pct is None
    assert result.months[0].estimate == 0          # El mismo mes del año anterior fue −50.
    assert result.months[0].low == 0
    assert any("cero o negativ" in note for note in result.notes)


def test_all_zero_sales():
    result = forecast.project(months(*[0] * 24))

    assert [(m.estimate, m.low, m.high) for m in result.months] == [(0, 0, 0)] * 3
    assert result.margin_pct is None and result.typical_error_pct is None


def test_it_needs_24_months():
    try:
        forecast.project(months(*[1] * 23))
    except ValueError:
        return
    raise AssertionError("debía rechazarlo")
