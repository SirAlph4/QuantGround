"""Exact allowlisted scaling. Never feed untrusted expressions to Pint."""

from decimal import Context, Decimal, localcontext
from functools import cache
from typing import Any

_SOURCE_UNITS = {
    "MW": "megawatt",
    "GW": "gigawatt",
    "W": "watt",
    "kW": "kilowatt",
    "Wh": "watt_hour",
    "kWh": "kilowatt_hour",
    "MWh": "megawatt_hour",
    "GWh": "gigawatt_hour",
    "TWh": "terawatt_hour",
    "kg": "kilogram",
    "t": "tonne",
    "kt": "kilotonne",
    "Mt": "megatonne",
    "km": "kilometer",
    "t/yr": "tonne/year",
    "m³/yr": "meter**3/year",
    "m3/yr": "meter**3/year",
    "dwt": "pennyweight",
    "acres": "acre",
    "years": "year",
    "months": "month",
}
# Claim-side aliases: a claim may spell a mass unit out where an evidence
# span uses the symbol. Everything else resolves through `_SOURCE_UNITS`.
_ROW_UNITS = {
    **_SOURCE_UNITS,
    "tonne": "tonne",
    "tonnes": "tonne",
}
_FAMILY = {
    "megawatt": "power",
    "gigawatt": "power",
    "watt": "power",
    "kilowatt": "power",
    "watt_hour": "energy",
    "kilowatt_hour": "energy",
    "megawatt_hour": "energy",
    "gigawatt_hour": "energy",
    "terawatt_hour": "energy",
    "kilogram": "mass",
    "tonne": "mass",
    "kilotonne": "mass",
    "megatonne": "mass",
    "kilometer": "length",
    "tonne/year": "mass_rate",
    "meter**3/year": "volume_rate",
    "pennyweight": "mass",
    "acre": "area",
    "year": "duration",
    "month": "duration",
}
# Same-family scaled pairs eligible for exact power-of-ten conversion.
# Factors themselves come from Pint, never from a local table.
_SCALED_PAIRS = frozenset(
    {
        ("gigawatt", "megawatt"),
        ("megawatt", "gigawatt"),
        ("megawatt_hour", "kilowatt_hour"),
        ("kilowatt_hour", "megawatt_hour"),
        ("gigawatt_hour", "megawatt_hour"),
        ("megawatt_hour", "gigawatt_hour"),
        ("kilowatt", "watt"),
        ("watt", "kilowatt"),
        ("terawatt_hour", "gigawatt_hour"),
        ("gigawatt_hour", "terawatt_hour"),
        ("watt_hour", "kilowatt_hour"),
        ("kilowatt_hour", "watt_hour"),
        ("kilogram", "tonne"),
        ("tonne", "kilogram"),
        ("kilotonne", "tonne"),
        ("tonne", "kilotonne"),
        ("megatonne", "kilotonne"),
        ("kilotonne", "megatonne"),
    }
)
_EXACT_FACTORS = (Decimal(1), Decimal(1000), Decimal("0.001"))


@cache
def _registry() -> Any:
    import pint

    return pint.UnitRegistry(non_int_type=Decimal)


def known_unit(unit: str) -> bool:
    return unit in _SOURCE_UNITS


def registry_units() -> frozenset[str]:
    """Allowlisted canonical names resolvable in the native registry.

    This is the application allowlist, not the full native registry, which
    also defines units this library deliberately excludes. Empty when Pint
    cannot be loaded.
    """
    try:
        registry = _registry()
    except Exception:
        return frozenset()
    resolved = set()
    for name in _FAMILY:
        try:
            registry.Unit(name)
        except Exception:
            continue
        resolved.add(name)
    return frozenset(resolved)


def same_unit_name(source_unit: object, row_unit: object) -> bool:
    """True when both sides map to the same curated registry name."""
    if type(source_unit) is not str or type(row_unit) is not str:
        return False
    source_name = _SOURCE_UNITS.get(source_unit)
    return source_name is not None and source_name == _ROW_UNITS.get(row_unit)


def scaled_factor(source_unit: object, row_unit: object) -> Decimal | None:
    """Only accept the exact factors 1, 1000 and 0.001 for compatible units.

    Identity (factor 1) applies to any allowlisted same-family pair; a
    power-of-ten factor requires an allowlisted scaled pair. Dimensionality
    equality is verified before the factor is trusted. Fail-closed.
    """
    if type(source_unit) is not str or type(row_unit) is not str:
        return None
    source_name = _SOURCE_UNITS.get(source_unit)
    target = _ROW_UNITS.get(row_unit)
    if source_name is None or target is None:
        return None
    if _FAMILY[source_name] != _FAMILY[target]:
        return None
    if source_name != target and (source_name, target) not in _SCALED_PAIRS:
        return None
    try:
        with localcontext(Context(prec=50)):
            registry = _registry()
            factor = registry.convert(Decimal(1), source_name, target)
            source_q = registry.Quantity(Decimal(1), source_name)
            target_q = registry.Quantity(Decimal(1), target)
        if type(factor) is not Decimal or not factor.is_finite():
            return None
        if factor not in _EXACT_FACTORS:
            return None
        if source_q.dimensionality != target_q.dimensionality or not source_q.dimensionality:
            return None
    except Exception:
        return None
    if source_name == target:
        return Decimal(1) if factor == 1 else None
    return factor


def scaled_unit_match(source_unit: str | None, row_unit: object) -> bool:
    """True when a scaled (or identity) exact conversion is supported."""
    return scaled_factor(source_unit, row_unit) is not None


def identity_unit_match(source_unit: str | None, row_unit: object) -> bool:
    """True only for allowlisted same-family units with exact identity factor."""
    return scaled_factor(source_unit, row_unit) == 1
