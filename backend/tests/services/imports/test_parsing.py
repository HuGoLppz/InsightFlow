"""Interpretación de valores sueltos leídos de CSV o Excel (IMPORT_FORMAT.md §2)."""

from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from app.services.imports.parsing import (
    ParseError,
    combine_date_and_time,
    parse_datetime,
    parse_decimal,
    parse_identifier,
    parse_local_datetime,
    parse_text,
    parse_time,
    to_utc,
)

LONDON = ZoneInfo("Europe/London")


# --- Texto ---------------------------------------------------------------

def test_text_strips_surrounding_spaces():
    assert parse_text("  WHITE HANGING HEART ") == "WHITE HANGING HEART"


def test_text_blank_is_null():
    assert parse_text("   ") is None


def test_text_missing_values_are_null():
    assert parse_text(None) is None
    assert parse_text(float("nan")) is None


def test_text_number_stored_by_excel_becomes_text():
    assert parse_text(20713) == "20713"


# --- Identificadores -----------------------------------------------------

def test_identifier_float_with_zero_decimals_becomes_integer_text():
    assert parse_identifier(17850.0) == "17850"


def test_identifier_text_with_zero_decimals_becomes_integer_text():
    assert parse_identifier("17850.0") == "17850"


def test_identifier_integer_becomes_text():
    assert parse_identifier(17850) == "17850"


def test_identifier_alphanumeric_is_kept_and_stripped():
    assert parse_identifier(" C536379 ") == "C536379"


def test_identifier_missing_is_null():
    assert parse_identifier(None) is None
    assert parse_identifier("") is None


def test_identifier_with_real_decimals_is_an_error():
    with pytest.raises(ParseError, match="decimales"):
        parse_identifier("12345.5")


def test_identifier_float_with_real_decimals_is_an_error():
    with pytest.raises(ParseError, match="decimales"):
        parse_identifier(12345.5)


# --- Números -------------------------------------------------------------

def test_decimal_from_text():
    assert parse_decimal("2.55") == Decimal("2.55")


def test_decimal_from_float_keeps_the_written_value_not_the_binary_one():
    # Decimal(2.55) daría 2.54999999999999982236431605997495353221893310546875
    assert parse_decimal(2.55) == Decimal("2.55")


def test_decimal_from_integer():
    assert parse_decimal(6) == Decimal(6)


def test_decimal_keeps_three_decimals():
    assert parse_decimal("0.001") == Decimal("0.001")


def test_decimal_with_comma_separator():
    assert parse_decimal("2,55", decimal_separator=",") == Decimal("2.55")


def test_decimal_missing_is_null():
    assert parse_decimal("") is None
    assert parse_decimal(None) is None
    assert parse_decimal(float("nan")) is None


def test_decimal_not_a_number_is_an_error():
    with pytest.raises(ParseError, match="número"):
        parse_decimal("abc")


def test_decimal_infinite_is_an_error():
    with pytest.raises(ParseError, match="número"):
        parse_decimal(float("inf"))


# --- Fechas --------------------------------------------------------------

def test_datetime_in_winter_london_equals_utc():
    result = parse_datetime(datetime(2010, 12, 1, 8, 26), LONDON)
    assert result == datetime(2010, 12, 1, 8, 26, tzinfo=timezone.utc)


def test_datetime_in_summer_london_is_one_hour_ahead_of_utc():
    result = parse_datetime(datetime(2011, 6, 14, 10, 37), LONDON)
    assert result == datetime(2011, 6, 14, 9, 37, tzinfo=timezone.utc)


def test_datetime_result_is_expressed_in_utc():
    result = parse_datetime(datetime(2011, 6, 14, 10, 37), LONDON)
    assert result.tzinfo == timezone.utc


def test_datetime_from_pandas_timestamp():
    result = parse_datetime(pd.Timestamp("2011-06-14 10:37"), LONDON)
    assert result == datetime(2011, 6, 14, 9, 37, tzinfo=timezone.utc)


def test_datetime_from_iso_text():
    result = parse_datetime("2011-06-14 10:37:00", LONDON)
    assert result == datetime(2011, 6, 14, 9, 37, tzinfo=timezone.utc)


def test_datetime_from_text_with_explicit_format():
    result = parse_datetime("14/06/2011 10:37", LONDON, date_format="%d/%m/%Y %H:%M")
    assert result == datetime(2011, 6, 14, 9, 37, tzinfo=timezone.utc)


def test_datetime_that_already_has_a_zone_is_not_relocated():
    aware = datetime(2011, 6, 14, 10, 37, tzinfo=timezone.utc)
    assert parse_datetime(aware, LONDON) == aware


def test_datetime_missing_is_null():
    assert parse_datetime("", LONDON) is None
    assert parse_datetime(None, LONDON) is None
    assert parse_datetime(pd.NaT, LONDON) is None


def test_datetime_unreadable_text_is_an_error():
    with pytest.raises(ParseError, match="fecha"):
        parse_datetime("ayer por la tarde", LONDON)


def test_datetime_ambiguous_at_end_of_summer_time_is_an_error():
    # 30/10/2011: en Londres las 01:30 ocurrieron dos veces.
    with pytest.raises(ParseError, match="ambigua"):
        parse_datetime(datetime(2011, 10, 30, 1, 30), LONDON)


def test_datetime_nonexistent_at_start_of_summer_time_is_an_error():
    # 27/03/2011: en Londres se pasó de 01:00 a 02:00; las 01:30 no existieron.
    with pytest.raises(ParseError, match="no existe"):
        parse_datetime(datetime(2011, 3, 27, 1, 30), LONDON)


# --- Números con formato regional (carencia 5) ---------------------------

def test_decimal_with_thousands_and_comma_separators():
    assert parse_decimal("1.234,56", decimal_separator=",", thousands_separator=".") == Decimal("1234.56")


def test_decimal_with_several_thousands_groups():
    assert parse_decimal("1.234.567,8", decimal_separator=",", thousands_separator=".") == Decimal("1234567.8")


def test_decimal_with_space_as_thousands_separator():
    assert parse_decimal("1 234,56", decimal_separator=",", thousands_separator=" ") == Decimal("1234.56")


def test_decimal_with_non_breaking_space_as_thousands_separator():
    assert parse_decimal("1 234,56", decimal_separator=",", thousands_separator=" ") == Decimal("1234.56")


def test_decimal_with_badly_placed_thousands_separator_is_an_error():
    # "1.5" con "." como separador de miles no es 15: es un archivo mal configurado.
    with pytest.raises(ParseError, match="separador de miles"):
        parse_decimal("1.5", decimal_separator=",", thousands_separator=".")


def test_decimal_without_thousands_separator_still_works_when_one_is_configured():
    assert parse_decimal("234,56", decimal_separator=",", thousands_separator=".") == Decimal("234.56")


@pytest.mark.parametrize("thousands", [None, " ", "'"])
@pytest.mark.parametrize("text", ["1.234", "1.000", "12.5", "-1.234", "(1.234 €)", "1.234,50", "1 234.5"])
def test_a_point_is_never_read_as_the_decimal_comma(text, thousands):
    # «1.234» con coma decimal son mil doscientos treinta y cuatro o un error, nunca 1,234.
    with pytest.raises(ParseError, match="separador decimal es «,»"):
        parse_decimal(text, decimal_separator=",", thousands_separator=thousands)


@pytest.mark.parametrize("text", ["1_000", "10_250", "1_0,5", "_5"])
def test_an_underscore_is_not_part_of_a_number(text):
    # Decimal() los acepta como en el código de Python: «10_250» es una referencia, no 10.250 €.
    with pytest.raises(ParseError, match="número válido"):
        parse_decimal(text, decimal_separator=",", thousands_separator=".")


@pytest.mark.parametrize("text", ["1.234,567.890", "1.234,5.6"])
def test_a_thousands_separator_after_the_decimals_is_an_error(text):
    with pytest.raises(ParseError, match="separador de miles"):
        parse_decimal(text, decimal_separator=",", thousands_separator=".")


def test_decimal_with_currency_symbol_after_the_number():
    assert parse_decimal("12,50 €", decimal_separator=",") == Decimal("12.50")


def test_decimal_with_currency_symbol_before_the_number():
    assert parse_decimal("£12.50") == Decimal("12.50")


def test_decimal_in_parentheses_is_negative():
    assert parse_decimal("(5,00)", decimal_separator=",") == Decimal("-5.00")


def test_decimal_in_parentheses_with_currency_symbol_is_negative():
    assert parse_decimal("(3,00 €)", decimal_separator=",") == Decimal("-3.00")


def test_decimal_with_trailing_minus_is_negative():
    assert parse_decimal("5,00-", decimal_separator=",") == Decimal("-5.00")


def test_decimal_with_two_signs_is_an_error():
    with pytest.raises(ParseError, match="número"):
        parse_decimal("(-5,00)", decimal_separator=",")


# --- Fechas numéricas y hora en otra columna (carencia 8) ----------------

def test_excel_serial_number_is_a_date_when_the_profile_says_so():
    assert parse_local_datetime(40513, numeric_dates="excel_serial") == datetime(2010, 12, 1)


def test_excel_serial_with_fraction_includes_the_time():
    # 0,35 días = 08:24
    assert parse_local_datetime(40513.35, numeric_dates="excel_serial") == datetime(2010, 12, 1, 8, 24)


def test_excel_serial_as_text_is_also_accepted():
    assert parse_local_datetime("40513", numeric_dates="excel_serial") == datetime(2010, 12, 1)


def test_number_in_date_column_without_profile_option_is_an_error():
    with pytest.raises(ParseError, match="número"):
        parse_local_datetime(40513)


def test_integer_date_with_explicit_format():
    assert parse_local_datetime(20101201, date_format="%Y%m%d") == datetime(2010, 12, 1)


def test_time_from_text():
    assert parse_time("10:37") == time(10, 37)


def test_time_from_text_with_seconds():
    assert parse_time("10:37:15") == time(10, 37, 15)


def test_time_with_explicit_format():
    assert parse_time("10.37", time_format="%H.%M") == time(10, 37)


def test_time_from_native_excel_value():
    assert parse_time(time(10, 37)) == time(10, 37)


def test_time_from_excel_day_fraction():
    assert parse_time(0.5, numeric_dates="excel_serial") == time(12, 0)


def test_unreadable_time_is_an_error():
    with pytest.raises(ParseError, match="hora"):
        parse_time("mediodía")


def test_date_and_time_columns_are_combined():
    assert combine_date_and_time(datetime(2011, 6, 14), time(10, 37)) == datetime(2011, 6, 14, 10, 37)


def test_date_that_already_has_a_time_cannot_take_another_one():
    with pytest.raises(ParseError, match="ya incluye una hora"):
        combine_date_and_time(datetime(2011, 6, 14, 9, 0), time(10, 37))


TWO_HOURS = timezone(timedelta(hours=2))


@pytest.mark.parametrize("value, time_format", [("10:00+02:00", None), ("10.00 +0200", "%H.%M %z")])
def test_a_time_with_its_own_zone_keeps_it(value, time_format):
    moment = combine_date_and_time(datetime(2024, 1, 1), parse_time(value, time_format))

    assert to_utc(moment, ZoneInfo("Europe/Madrid")) == datetime(2024, 1, 1, 8, tzinfo=timezone.utc)


def test_the_zone_of_the_date_counts_if_the_time_has_none():
    day = datetime(2024, 1, 1, tzinfo=TWO_HOURS)

    assert combine_date_and_time(day, time(10)) == datetime(2024, 1, 1, 10, tzinfo=TWO_HOURS)
    assert combine_date_and_time(day, time(10, tzinfo=TWO_HOURS)) == datetime(
        2024, 1, 1, 10, tzinfo=TWO_HOURS)


def test_a_date_and_a_time_in_different_zones_are_an_error():
    with pytest.raises(ParseError, match="zonas horarias distintas"):
        combine_date_and_time(datetime(2024, 1, 1, tzinfo=TWO_HOURS), time(10, tzinfo=timezone.utc))


def test_to_utc_uses_the_profile_zone_for_local_times():
    assert to_utc(datetime(2011, 6, 14, 10, 37), ZoneInfo("Europe/Madrid")) == datetime(
        2011, 6, 14, 8, 37, tzinfo=timezone.utc)


# --- Valores que no se pueden guardar: error de la fila, no de la carga -----------------

@pytest.mark.parametrize("parse", [parse_text, parse_identifier, parse_decimal,
                                   parse_local_datetime, parse_time])
def test_a_null_character_is_an_error_that_does_not_repeat_it(parse):
    # PostgreSQL no admite el carácter nulo, tampoco dentro del mensaje de la incidencia.
    with pytest.raises(ParseError, match="carácter nulo") as error:
        parse("ab\x00c")
    assert "\x00" not in str(error.value)


def test_an_identifier_can_have_500_characters_but_no_more():
    assert parse_identifier("x" * 500) == "x" * 500
    with pytest.raises(ParseError, match="501 caracteres"):
        parse_identifier("x" * 501)


@pytest.mark.parametrize("value", [99_999_999, 10**400, 1e300, "99999999", "9" * 400])
def test_an_excel_serial_out_of_the_calendar_is_an_error(value):
    with pytest.raises(ParseError):
        parse_local_datetime(value, numeric_dates="excel_serial")


def test_a_huge_number_is_not_a_time():
    with pytest.raises(ParseError):
        parse_time(10**400, numeric_dates="excel_serial")


@pytest.mark.parametrize("zone", ["Europe/Madrid", "Europe/Berlin", "America/New_York", "UTC"])
@pytest.mark.parametrize("text", ["0001-01-01", "9999-12-31T23:59:59", "0001-01-01T00:00+14:00"])
def test_the_first_and_last_years_of_the_calendar_are_not_real_dates(zone, text):
    # Muchos programas los escriben para decir «sin fecha».
    with pytest.raises(ParseError, match="no es una fecha real"):
        parse_datetime(text, ZoneInfo(zone))
