"""Interpretación de valores sueltos leídos de CSV o Excel (IMPORT_FORMAT.md §2)."""

from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from app.services.imports.parsing import (
    ParseError,
    parse_datetime,
    parse_decimal,
    parse_identifier,
    parse_text,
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
