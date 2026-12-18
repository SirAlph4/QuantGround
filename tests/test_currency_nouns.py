"""Trailing currency nouns: strip only on marker agreement.

An ambiguous noun (``dollars``) never sets currency: bare ``5 million
dollars`` stays a unit capture and ``$5m dollars`` stays
currency-unresolved. Singleton nouns that denote one currency (``euros``,
``yen``, ``yuan``) set currency only without a marker; a conflicting
marker rejects outright.
"""

from decimal import Decimal

import pytest

from quantground import recognize
from quantground.recognition import Endpoint
from quantground.recognition.adapter import recognize as parse_interval


def _endpoint(text: str) -> Endpoint:
    expressions = recognize(text)
    assert expressions, text
    return expressions[0].endpoints[0]


@pytest.mark.parametrize(
    ("text", "value", "currency"),
    [
        ("€5m euros", "5000000", "EUR"),
        ("US$5m dollars", "5000000", "USD"),
        ("HK$5m dollars", "5000000", "HKD"),
        ("JPY5m yen", "5000000", "JPY"),
        ("CNY5m yuan", "5000000", "CNY"),
    ],
)
def test_resolved_marker_noun_agrees(text: str, value: str, currency: str) -> None:
    endpoint = _endpoint(text)
    assert endpoint.value == Decimal(value)
    assert endpoint.currency == currency
    assert endpoint.unit is None


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("$5m dollars", "5000000"),
        ("$5 dollar", "5"),
        ("¥5m yen", "5000000"),
    ],
)
def test_unresolved_marker_noun_stays_unresolved(text: str, value: str) -> None:
    endpoint = _endpoint(text)
    assert endpoint.value == Decimal(value)
    assert endpoint.currency is None
    assert endpoint.unit is None


@pytest.mark.parametrize(
    ("text", "value", "currency"),
    [
        ("5 million yen", "5000000", "JPY"),
        ("5 million euros", "5000000", "EUR"),
        ("five million yuan", "5000000", "CNY"),
    ],
)
def test_bare_singleton_noun_sets_currency(text: str, value: str, currency: str) -> None:
    endpoint = _endpoint(text)
    assert endpoint.value == Decimal(value)
    assert endpoint.currency == currency
    assert endpoint.unit is None


def test_bare_ambiguous_dollars_stays_unit_capture() -> None:
    endpoint = _endpoint("5 million dollars")
    assert endpoint.currency is None
    assert endpoint.unit == "dollars"


@pytest.mark.parametrize(
    "text",
    [
        "€5m dollars",
        "$5m euros",
        "USD5m euros",
        "£5m dollars",
        "$80 dollars/t",
    ],
)
def test_conflicts_reject(text: str) -> None:
    # Interval parsing refuses a marker/noun conflict outright; the discovery
    # wrapper may still report a shorter span it can parse on its own.
    assert parse_interval(text) is None, text
