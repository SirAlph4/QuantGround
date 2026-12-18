"""Controlled Pint identity and scaling over the allowlisted units."""

from decimal import Decimal

import pytest

from quantground.verification.physical_units import (
    identity_unit_match,
    registry_units,
    same_unit_name,
    scaled_factor,
    scaled_unit_match,
)


@pytest.mark.parametrize("bad", [None, 0, True, b"MW", ("MW",), ["MW"], {}, {"MW"}])
def test_non_string_units_never_match(bad: object) -> None:
    assert same_unit_name("MW", bad) is False
    assert scaled_factor("MW", bad) is None
    assert same_unit_name(bad, "MW") is False
    assert scaled_factor(bad, "MW") is None


def test_registry_is_controlled_allowlist() -> None:
    units = registry_units()
    assert units
    for forbidden in ("bp", "percent", "USD", "EUR", "ppm", "ton"):
        assert forbidden not in units


def test_identity_and_scaled_matches() -> None:
    assert identity_unit_match("MW", "MW")
    assert identity_unit_match("t", "tonnes")
    assert not identity_unit_match("GW", "MW")
    assert scaled_factor("GW", "MW") == Decimal("1000")
    assert scaled_factor("MW", "GW") == Decimal("0.001")
    assert scaled_factor("t", "kg") == Decimal("1000")
    assert scaled_unit_match("GW", "MW")
    assert not scaled_unit_match("GB/s", "GB/s")
    assert same_unit_name("t", "tonnes")


def test_dimension_and_unknown_units_fail_closed() -> None:
    assert scaled_factor("MW", "MWh") is None
    assert scaled_factor("MW", "mw") is None
    assert scaled_factor("MW", "USD") is None
    assert scaled_factor("t", "t/yr") is None
