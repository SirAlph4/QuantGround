"""Trailing currency nouns: strip only on marker agreement.

Unqualified dollars default to USD. Singleton nouns (``euros``,
``yen``, ``yuan``) set currency only without a marker; a conflicting
marker rejects outright.
"""

from decimal import Decimal

import pytest

from quantground import recognize, verify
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


@pytest.mark.parametrize(
    "text,code,defaulted",
    [
        ("5 million dollars", "USD", True),
        ("$5m dollars", "USD", True),
        ("$5 dollar", "USD", True),
        ("$5", "USD", True),
        ("5 dollar", "USD", True),
        ("$5m US dollars", "USD", False),
        ("US$5", "USD", False),
        ("$5 CAD", "CAD", False),
        ("$5 Canadian dollars", "CAD", False),
        ("5 Australian dollars", "AUD", False),
        ("HK$5", "HKD", False),
        ("S$5", "SGD", False),
        ("5 Singapore dollars", "SGD", False),
        ("NZ$5", "NZD", False),
        ("5 New Zealand dollars", "NZD", False),
    ],
)
def test_dollar_provenance(text: str, code: str, defaulted: bool) -> None:
    endpoint = _endpoint(text)
    assert endpoint.currency == code
    assert endpoint.currency_defaulted is defaulted
    assert endpoint.unit is None
    assert text[slice(*endpoint.span)] == text


@pytest.mark.parametrize(
    "text",
    [
        "€5m dollars",
        "$5m euros",
        "USD5m euros",
        "£5m dollars",
        "$80 dollars/t",
        "€5m dollars per share",
        "€5m/t dollars",
        "€5m euros/t",
        "$5m dollars/t",
        "80 EUR/t dollars",
        "80 EUR/t euros",
        "$80/t dollars",
        "€5m ₹",
        "€5m €",
        "€5m Japanese yen",
        "C$5m US dollars",
        "10 Chinese yen",
    ],
)
def test_conflicts_reject(text: str) -> None:
    # Interval parsing refuses a marker/noun conflict outright; public discovery
    # must not salvage a shorter span from the malformed phrase either.
    assert parse_interval(text) is None, text
    assert recognize(text) == (), text


@pytest.mark.parametrize(
    ("source", "claim"),
    [
        ("€5m dollars", "EUR 5000000"),
        ("$5m euros", "USD 5000000"),
        ("USD5m euros", "USD 5000000"),
        ("€5m euros/t", "EUR 5000000"),
        ("€5m dollars per share", "EUR 5000000"),
        ("€5m/t dollars", "EUR 5000000/t"),
        ("80 EUR/t dollars", "EUR 80/t"),
        ("80 EUR/t euros", "EUR 80/t"),
        ("€5m ₹", "EUR 5000000"),
    ],
)
def test_conflicting_currency_evidence_never_supported(source: str, claim: str) -> None:
    result = verify(source, claim)
    assert result.status != "SUPPORTED", result
    assert result.reason != "matched"


def test_conflict_does_not_hide_neighboring_quantity() -> None:
    source = "€5m dollars; later €3m euros"
    result = recognize(source)
    assert [source[slice(*expr.span)] for expr in result] == ["€3m euros"]
    assert verify("A $5m French fund.", "USD 5000000").status == "SUPPORTED"
    assert verify("Cost €5m euros were spent.", "EUR 5000000").status == "SUPPORTED"
