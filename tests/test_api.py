from decimal import Decimal, localcontext

import pytest

from quantground import recognize, verify


def test_original_offsets_and_order() -> None:
    source = "⚡ A’s capacity: about 1.5 GW, costing US$2.5 billion."
    power, cost = recognize(source)
    assert source[slice(*power.span)] == "about 1.5 GW"
    assert source[slice(*power.endpoints[0].span)] == "1.5 GW"
    assert power.operator == "approx"
    assert source[slice(*cost.span)] == "US$2.5 billion"
    assert cost.endpoints[0].value == Decimal("2500000000")
    assert cost.endpoints[0].currency == "USD"


def test_exact_arithmetic() -> None:
    with localcontext() as context:
        context.prec = 5
        assert (
            verify("Output: 9007199254740993 GW.", "9007199254740993000 MW").status == "SUPPORTED"
        )
        assert verify("Output: 9007199254740993 GW.", "9007199254740993001 MW").status == "MISMATCH"


@pytest.mark.parametrize(
    ("source", "claim"),
    [
        ("The company committed US$2.5 billion.", "USD 2,500 million"),
        ("$10", "USD 10"),
        ("USD 10", "$10"),
        ("$2.5 billion", "$2,500 million"),
        ("10 dollars", "USD 10"),
        ("The cost was €20.", "20 EUR"),
        ("Capacity was 1.5 GW.", "1500 MW"),
        ("Energy was 1 MWh.", "1000 kWh"),
        ("Mass: 2 tonnes.", "2000 kg"),
        ("The price is 80 EUR/t.", "EUR 80 per tonne"),
        ("Added three hundred jobs.", "300 jobs"),
        ("Total: ₹1.5 crore.", "INR 15 million"),
        ("Yield was at least 2 percent.", "≥2%"),
        ("About five million users.", "roughly 5000000 users"),
        ("It was 3/4.", "0.75"),
        ("It was 2e-3.", "0.002"),
        ("It was minus ten.", "-10"),
        ("Capacity: 1 MW to 2 MW.", "1 MW to 2 MW"),
        ("No issues. Capacity was 4 MW.", "4 MW"),
    ],
)
def test_supported(source: str, claim: str) -> None:
    result = verify(source=source, claim=claim)
    assert result.status == "SUPPORTED", result
    assert result.reason == "matched"
    assert result.claim is not None
    assert result.evidence == recognize(source)


@pytest.mark.parametrize(
    ("source", "claim", "status"),
    [
        ("€10", "EUR 11", "MISMATCH"),
        ("€10", "USD 10", "MISMATCH"),
        ("USD 10", "10", "MISMATCH"),
        ("10 MW", "10 MWh", "MISMATCH"),
        ("10%", "10 bp", "MISMATCH"),
        ("USD 80/t", "USD 80", "MISMATCH"),
        ("at most 30%", "30%", "MISMATCH"),
        ("about 30%", "30%", "MISMATCH"),
        ("1 to 3", "2", "MISMATCH"),
        ("$10", "CAD 10", "MISMATCH"),
        ("Rs 5 crore", "INR 5 crore", "AMBIGUOUS"),
        ("Output: 5 MW and 7 MW.", "5 MW", "AMBIGUOUS"),
        ("5 MW, then 5 MW", "5 MW", "AMBIGUOUS"),
        ("No records.", "20", "INSUFFICIENT_EVIDENCE"),
        ("It did not cost EUR 20.", "EUR 20", "INSUFFICIENT_EVIDENCE"),
        ("We never had 40 employees.", "40 employees", "INSUFFICIENT_EVIDENCE"),
        ("Yield: 4%", "almost certainly 4%", "UNSUPPORTED_INPUT"),
        ("Output: 1 MW.", "1/3", "UNSUPPORTED_INPUT"),
        ("10", "NaN", "UNSUPPORTED_INPUT"),
        ("10", "", "UNSUPPORTED_INPUT"),
        ("5 widgets", "5 widgets", "UNSUPPORTED_INPUT"),
    ],
)
def test_not_supported(source: str, claim: str, status: str) -> None:
    result = verify(source, claim)
    assert result.status == status, result
    assert result.reason and result.reason != "matched"


@pytest.mark.parametrize(
    ("source", "claim"),
    [
        ("USD 80 per share", "USD 80"),
        ("EUR 80 (per tonne)", "EUR 80"),
        ("EUR 80, per share", "EUR 80"),
        ("EUR 80 a month", "EUR 80"),
        ("5 MW or more", "5 MW"),
        ("5 MW + 3 MW", "5 MW"),
        ("5 MW to 10 million", "10 million"),
        ("5 to 10 million", "10 million"),
        ("1 to 2 to 3", "3"),
        ("5 and a half million", "5"),
        ("1.2.3", "1.2"),
        ("1/3", "1"),
        ("one third", "1"),
        ("5-10 million", "10 million"),
        ("5 - 10 million", "10 million"),
        ("between 5 and 10 MW", "10 MW"),
        ("5 MW/day", "5 MW"),
        ("zero GW", "0 MW"),
        ("1e999", "1"),
        ("USD $5", "USD 5"),
        ("€2bn USD", "€2bn"),
        ("did n\u00adot employ 30 analysts", "30 analysts"),
        ("not more than 5 MW", ">5 MW"),
        ("almost 5 MW", "5 MW"),
        ("5 MW to 10 MW", "5 MW"),
        ("1,23,456 USD", "456 USD"),
        ("1" * 385, "1"),
    ],
)
def test_no_partial_support(source: str, claim: str) -> None:
    assert verify(source, claim).status != "SUPPORTED"


def test_whitespace_offsets_and_empty_source() -> None:
    result = verify("Total: €5.", "  EUR 5  ")
    assert result.claim and result.claim.span == (2, 7)
    assert result.status == "SUPPORTED"
    assert recognize("") == ()
    assert verify("", "0").status == "INSUFFICIENT_EVIDENCE"


def test_malformed_unit_denominator_is_not_scalar() -> None:
    # A unit token carrying its own denominator must not be truncated to the
    # bare number: "5 MW/day" is not evidence for the scalar claim "5".
    for source, claim in (("5 MW/day", "5"), ("100 MW/day", "100")):
        assert recognize(source) == (), source
        assert verify(source, claim).status != "SUPPORTED", source
