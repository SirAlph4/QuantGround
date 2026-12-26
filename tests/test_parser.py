"""Interval regressions, including Quantulum3 cases (see NOTICE and UPSTREAM.md)."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from quantground.recognition import adapter
from quantground.recognition.adapter import recognize


@pytest.mark.parametrize(
    ("text", "values", "calls"),
    [
        ("$5b", ("5E+9",), 1),
        ("0", ("0",), 1),
        ("-12 MW", ("-12",), 1),
        ("zero widgets", ("0",), 2),
        ("bogus", (), 1),
        ("1 to 2", ("1", "2"), 2),
    ],
)
def test_magnitude_work_per_endpoint(text: str, values: tuple[str, ...], calls: int) -> None:
    with patch.object(adapter, "magnitude", wraps=adapter.magnitude) as parse:
        result = recognize(text)
    assert (tuple(str(end.value) for end in result.endpoints) if result else ()) == values
    assert parse.call_count == calls


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("one hundred and five", "105.0"),
        ("one hundred million", "100000000.0"),
        ("one hundred and five million", "105000000.0"),
        ("twenty", "20.0"),
        ("zero", "0.0"),
        ("zero point five", "0.5"),
        ("zero point zero million", "0.0"),
        ("zero million", "0"),
        ("5 hundred", "500"),
        ("15 hundred", "1500"),
        ("5.5 hundred", "550"),
        ("0 hundred", "0"),
        ("5 hundred thousand", "500000"),
        ("5 hundred million", "500000000"),
        ("15 hundred thousand", "1500000"),
        ("0.5 hundred", "50"),
        ("MINUS TEN", "-10.0"),
        ("Minus ten", "-10.0"),
        ("Negative five", "-5"),
        ("minus twenty one point zero five", "-21.05"),
        ("two point oh five million", "2050000.0"),
        ("two hundred fifty thousand and twenty two", "250022.0"),
        ("ninety nine", "99.0"),
        ("two thousand six hundred forty five", "2645.0"),
        ("seven million five hundred twenty thousand", "7520000.0"),
        ("minus ten", "-10.0"),
        ("twenty-one", "21"),
        ("one-hundred", "100"),
        ("one-hundred-and-five", "105"),
        ("twenty-one-thousand", "21000"),
        ("fifteen hundred", "1500"),
        ("twenty-one hundred", "2100"),
        ("fifteen hundred thousand", "1500000"),
        ("5 hundreds", "500"),
        ("five hundreds", "500"),
        ("5 millions", "5000000"),
        ("1e6", "1000000"),
        ("1.5e2", "150"),
        ("2e-3", "0.002"),
        ("a million", "1000000"),
        ("a hundred", "100"),
        ("a hundred and five", "105"),
        ("half a million", "500000"),
        ("half a hundred", "50"),
        ("half-a-million", "500000"),
        ("1/2", "0.5"),
        ("3/4", "0.75"),
        ("1/40", "0.025"),
        ("2 1/2", "2.5"),
        ("1/2 million", "500000"),
        (
            "two million three hundred and forty-five thousand "
            "six hundred and seventy-eight point zero nine",
            "2345678.09",
        ),
    ],
)
def test_upstream_spellout_values(text: str, expected: str) -> None:
    result = recognize(text)
    assert result and result.operator == "eq" and len(result.endpoints) == 1
    assert result.endpoints[0].value == Decimal(expected)


@pytest.mark.parametrize(
    ("text", "operator", "value", "unit", "currency", "denominator"),
    [
        ("nine analysts", "eq", "9", "analysts", None, None),
        ("9 Analysts", "eq", "9", "analysts", None, None),
        ("1 Data Center", "eq", "1", "data centers", None, None),
        ("1 data centre", "eq", "1", "data centers", None, None),
        ("12 data centres", "eq", "12", "data centers", None, None),
        ("1 analyst", "eq", "1", "analysts", None, None),
        ("one analyst", "eq", "1", "analysts", None, None),
        ("1 GPU", "eq", "1", "GPUs", None, None),
        ("1 data center", "eq", "1", "data centers", None, None),
        ("1 person", "eq", "1", "people", None, None),
        ("204 convenience stores", "eq", "204", "convenience stores", None, None),
        ("29 times earnings", "eq", "29", "times earnings", None, None),
        ("5mn t/yr", "eq", "5000000", "t/yr", None, None),
        ("5 million tonnes/year", "eq", "5000000", "t/yr", None, None),
        ("42-megawatt", "eq", "42", "MW", None, None),
        ("close to 30pc", "approx", "30", "%", None, None),
        ("nearly 30%", "approx", "30", "%", None, None),
        ("≥30%", "gte", "30", "%", None, None),
        ("≤30%", "lte", "30", "%", None, None),
        (">=30%", "gte", "30", "%", None, None),
        ("<=30%", "lte", "30", "%", None, None),
        ("≥ 30%", "gte", "30", "%", None, None),
        ("Minus 30%", "eq", "-30", "%", None, None),
        ("C$5 million", "eq", "5000000", None, "CAD", None),
        ("AU$5 million", "eq", "5000000", None, "AUD", None),
        ("HK$5 million", "eq", "5000000", None, "HKD", None),
        ("5 million USD", "eq", "5000000", None, "USD", None),
        ("two million analysts", "eq", "2000000", "analysts", None, None),
        ("9 people", "eq", "9", "people", None, None),
        ("more than 40", "gt", "40", None, None, None),
        ("$1,033 per kilowatt", "eq", "1033", None, "USD", "kW"),
        ("1,23,456 INR", "eq", "123456", None, "INR", None),
        ("₹1.5 crore", "eq", "15000000", None, "INR", None),
        # Rs marker: magnitude licensed (INR power), currency stays
        # unresolved — Rs alone does not establish INR (PKR/NPR exist).
        ("Rs 7,545 crore", "eq", "75450000000", None, None, None),
        ("Rs. 74.5 lakh", "eq", "7450000", None, None, None),
        ("Rs.3 crore", "eq", "30000000", None, None, None),
        ("Rs 8,500-crore", "eq", "85000000000", None, None, None),
        # Hyphen before scale word (digit/decimal + scale only).
        ("US$284-billion", "eq", "284000000000", None, "USD", None),
        ("$2.5-billion", "eq", "2500000000", None, "USD", None),
        ("5-million", "eq", "5000000", None, None, None),
        ("US$2.5bn", "eq", "2500000000", None, "USD", None),
        ("A$500 million", "eq", "500000000", None, "AUD", None),
        ("CA$5 million", "eq", "5000000", None, "CAD", None),
        ("¥500 million", "eq", "500000000", None, None, None),
        ("\u221218%", "eq", "-18", "%", None, None),
        ("0.10 percentage points", "eq", "0.10", "pp", None, None),
        ("10 basis points", "eq", "10", "bp", None, None),
        ("10 GB/s", "eq", "10", "GB/s", None, None),
        ("10 Gb/s", "eq", "10", "Gb/s", None, None),
        (
            "9007199254740993.000000000000001bn",
            "eq",
            "9007199254740993000000000.000001",
            None,
            None,
            None,
        ),
        # A captured noun is not necessarily a supported unit for verification.
        ("3 widgets", "eq", "3", "widgets", None, None),
        ("1 widget", "eq", "1", "widget", None, None),
        ("5 headcount", "eq", "5", "headcount", None, None),
        ("5 children", "eq", "5", "children", None, None),
        ("1 child", "eq", "1", "child", None, None),
        ("5 today", "eq", "5", "today", None, None),
        # Magnitude-first: glued money scales keep full magnitude, no unit.
        ("$5b", "eq", "5000000000", None, "USD", None),
        ("$5k", "eq", "5000", None, "USD", None),
        ("$5T", "eq", "5000000000000", None, "USD", None),
    ],
)
def test_recognize_cited_span(
    text: str,
    operator: str,
    value: str,
    unit: str | None,
    currency: str | None,
    denominator: str | None,
) -> None:
    prefix = "A\u2019s report: "
    source = prefix + text + "."
    result = recognize(source, len(prefix), len(source) - 1)
    assert result and result.operator == operator
    assert source[slice(*result.span)] == text
    (point,) = result.endpoints
    assert (point.value, point.unit, point.currency, point.denominator) == (
        Decimal(value),
        unit,
        currency,
        denominator,
    )


@pytest.mark.parametrize("text", ["1-2", "1 - 2", "-1 - 2", "1 - -2", "-1--2", "1—2"])
def test_upstream_range_split(text: str) -> None:
    result = recognize(text)
    assert result and result.operator == "range"
    assert [point.value for point in result.endpoints] == [
        Decimal(text[slice(*point.span)]) for point in result.endpoints
    ]


def test_no_range_inference() -> None:
    result = recognize("100 MW to 2 GW")
    assert result and result.operator == "range"
    assert [(p.value, p.unit, p.span) for p in result.endpoints] == [
        (Decimal(100), "MW", (0, 6)),
        (Decimal(2), "GW", (10, 14)),
    ]
    other = recognize("$5\u201310m")
    assert other is None


def test_spellout_strict_single_endpoint() -> None:
    result = recognize("one hundred")
    assert result and result.operator == "eq" and len(result.endpoints) == 1
    (point,) = result.endpoints
    assert (point.value, point.unit, point.currency, point.denominator, point.span) == (
        Decimal(100),
        None,
        None,
        None,
        (0, 11),
    )


def test_rs_marker_magnitude_only() -> None:
    # Rs/Rs. license lakh/crore magnitude; currency stays None and
    # Indic digit grouping remains INR-only (deliberate asymmetry).
    point = recognize("Rs 7,545 crore").endpoints[0]  # type: ignore[union-attr]
    assert (point.currency_token, point.currency, point.unit) == ("Rs", None, None)
    point = recognize("Rs. 74.5 lakh").endpoints[0]  # type: ignore[union-attr]
    assert (point.currency_token, point.currency, point.unit) == ("Rs.", None, None)
    assert recognize("Rs 1,23,456") is None
    assert recognize("PKR 7,545 crore") is None


def test_hyphen_scale_digit_only() -> None:
    # Space-around-hyphen and fraction prefixes never license the
    # hyphen-scale path; ranges keep rejecting.
    assert recognize("284- billion") is None
    assert recognize("284 -billion") is None
    assert recognize("1/2-billion") is None
    assert recognize("5-10-million") is None
    point = recognize("-284-billion").endpoints[0]  # type: ignore[union-attr]
    assert point.value == Decimal("-284000000000")
    result = recognize("284-billion - 300-billion")
    assert result and result.operator == "range"
    assert [p.value for p in result.endpoints] == [Decimal("284000000000"), Decimal("300000000000")]


def test_bln_scale_abbreviation() -> None:
    point = recognize("USD 45bln").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency) == (Decimal("45000000000"), "USD")
    point = recognize("45bln").endpoints[0]  # type: ignore[union-attr]
    assert point.value == Decimal("45000000000")


def test_rmb_and_spaced_symbol_combos() -> None:
    point = recognize("RMB 916 million").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency) == (Decimal("916000000"), "CNY")
    point = recognize("5299 RMB").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency) == (Decimal(5299), "CNY")
    point = recognize("US $11.12 billion").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency) == (Decimal("11120000000"), "USD")
    point = recognize("HK $5 million").endpoints[0]  # type: ignore[union-attr]
    assert point.currency == "HKD"


def test_qualified_yen_yuan_phrases() -> None:
    point = recognize("154.52 Japanese yen").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency, point.unit) == (Decimal("154.52"), "JPY", None)
    point = recognize("32.7 billion Chinese yuan").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.currency) == (Decimal("32700000000"), "CNY")
    # Mismatched qualifier conflicts fail closed; FX spans never parse
    # as a single qualified amount.
    assert recognize("10 Chinese yen") is None
    assert recognize("$1 = 154.52 Japanese yen") is None


def test_ordinal_words_not_captured_as_units() -> None:
    # Ordinal denominators outside the terminating word-fraction
    # vocabulary must reject outright, never integer-plus-ordinal-unit.
    for text in (
        "one third",
        "two thirds",
        "one sixth",
        "one seventh",
        "one ninth",
        "one twentieth",
    ):
        assert recognize(text) is None, text
    # In-vocabulary word fractions still parse exactly via magnitude.
    point = recognize("one fourth").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.unit) == (Decimal("0.25"), None)
    # "second" is a legitimate time unit, not blocked as an ordinal.
    point = recognize("one second").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.unit) == (Decimal(1), "second")
    assert recognize("second quarter") is None


def test_terminating_word_fractions_exact() -> None:
    # 1/10, 1/100, 1/1000 terminate in Decimal: exactly representable.
    for text, value in (
        ("one tenth", "0.1"),
        ("three tenths", "0.3"),
        ("one hundredth", "0.01"),
        ("two hundredths", "0.02"),
        ("one thousandth", "0.001"),
    ):
        point = recognize(text).endpoints[0]  # type: ignore[union-attr]
        assert (point.value, point.unit) == (Decimal(value), None), text
    point = recognize("5 seconds").endpoints[0]  # type: ignore[union-attr]
    assert (point.value, point.unit) == (Decimal(5), "seconds")


def test_hyphenated_bp_pp_canonicalized() -> None:
    for text, unit in (
        ("10 basis-point", "bp"),
        ("10 basis points", "bp"),
        ("10 percentage-point", "pp"),
        ("10 percentage-points", "pp"),
    ):
        point = recognize(text).endpoints[0]  # type: ignore[union-attr]
        assert (point.value, point.unit) == (Decimal(10), unit), text


def test_range_explicit_scale_not_inherited() -> None:
    assert recognize("$5 - $6 million") is None
    assert recognize("$5 million - 6") is None
    assert recognize("5 - $6 million") is None
    assert recognize("5-10 million") is None
    assert recognize("two - three hundred") is None
    hundred = recognize("two hundred - one thousand")
    assert hundred and [p.value for p in hundred.endpoints] == [Decimal(200), Decimal(1000)]
    result = recognize("$5 million - $6 million")
    assert result and [p.value for p in result.endpoints] == [Decimal(5000000), Decimal(6000000)]


@pytest.mark.parametrize(
    "text",
    [
        "several hundred years",
        "one and two",
        "one two",
        "twenty thirty",
        "million",
        "three million million",
        "1,23,456 USD",
        "1,234,56 INR",
        "3m",
        "1.2.3",
        "twenty-ten",
        "one thousand five hundred million",
        "one point ",
        "one thousand million",
        "one point twenty",
        "one million one million",
        "4 to 5 to 9",
        "1-2-3",
        "declined by 18%",
        "€10 million per share",
        "€2bn USD",
        "USD $4",
        "20x growth",
        "100 MW/day",
        "2 million 5mn",
        "5±2",
        "NaN",
        "1e999",
        "zero hundred",
        "hundred",
        "Minus",
        "Negative",
        "$5 analysts",
        "5 analysts USD",
        "5 per analyst",
        "1analysts",
        "1analyst",
        "1 gpu",
        "$3 mm",
        "5 millionss",
        "1 Gpus",
        "9 ANALYSTS",
        "two thousand fifteen hundred",
        "hundred hundred",
        "5millions",
        "one thousand millions",
        "1e-999",
        "1e6 million",
        "1e6 millions",
        "a millions",
        "half a millions",
        "a half million",
        "1/3",
        "1/6",
        "1/0",
        "1 3/2",
        "5 years old",
        "5 per",
        "rose by 5%",
        "5 five",
        "5M",
        "5MM",
        "12.5kgx",
        "5MWx",
        "5USD",
        "5 bn-",
        "5 one-hundred",
        "5 million-fold",
        "1.5...",
        "5..",
        "5,.",
    ],
)
def test_no_partial_or_ambiguous_match(text: str) -> None:
    assert recognize(text) is None


@pytest.mark.parametrize(
    ("text", "value", "unit"),
    [
        ("5 MW.", "5", "MW"),
        ("5 MW,", "5", "MW"),
        ("$5 million.", "5000000", None),
        ("5 million.", "5000000", None),
        ("5.", "5", None),
        ("10 meters", "10", "meters"),
        ("5 years", "5", "years"),
        ("5 analysts.", "5", "analysts"),
        ("12 data centers.", "12", "data centers"),
    ],
)
def test_trailing_punctuation_and_unknown_unit(text: str, value: str, unit: str | None) -> None:
    result = recognize(text)
    assert result and result.operator == "eq" and len(result.endpoints) == 1
    # Endpoint/expression spans stay the original slice, punctuation included.
    assert result.span == (0, len(text))
    (point,) = result.endpoints
    assert point.span == (0, len(text))
    assert (point.value, point.unit) == (Decimal(value), unit)
