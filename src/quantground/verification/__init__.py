"""Verify a single numerical expression against original source text."""

import re
from dataclasses import dataclass
from enum import StrEnum

from ..recognition import Endpoint, Expression, recognize
from ..recognition.adapter import count_unit_key
from ..recognition.adapter import recognize as parse_interval
from .decimal_math import exact_product
from .physical_units import known_unit, scaled_factor


class Status(StrEnum):
    SUPPORTED = "SUPPORTED"
    MISMATCH = "MISMATCH"
    AMBIGUOUS = "AMBIGUOUS"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED_INPUT = "UNSUPPORTED_INPUT"


@dataclass(frozen=True)
class VerificationResult:
    """Parsed claim and candidate evidence, even when comparison abstains."""

    status: Status
    reason: str
    claim: Expression | None
    evidence: tuple[Expression, ...]


_NEGATION = re.compile(r"\b(?:not|never|no|without)\b|n['’]t\b", re.I)
_CONTEXT = re.compile(
    r"(?:[+\-−–—/~≈<>≤≥±]|\b(?:between|almost|nearly|roughly|around|about|approximately|"
    r"over|under|up to|at least|at most|more than|less than|minus|negative|approaching))\s*$"
    r"|\bbetween\b[^\n]*\band\s*$",
    re.I,
)
_PER_UNIT = re.compile(
    r"^\s*[,;]?\s*\(?\s*(?:per|each|every|annually|monthly|"
    r"(?:a|an)\s+(?:share|unit|day|week|month|year|hour))\b",
    re.I,
)
_TRAILING_BOUND = re.compile(
    r"^\s*(?:or\s+(?:more|less|fewer)|and\s+above|at\s+(?:least|most))\b", re.I
)
# Normalize only for rejection checks. Never compute offsets in modified text.
_SEAL_MAP = str.maketrans({"\u200b": None, "\u00ad": None, "‑": " ", "а": "a", "е": "e"})
_LABELS = frozenset({"%", "bp", "pp", "times", "times earnings"})


def _context_reason(text: str, expr: Expression) -> str | None:
    start, end = expr.span
    before = text[:start].translate(_SEAL_MAP)
    segment = re.split(r"[.;,\n!?]|\bbut\b", before, flags=re.I)[-1]
    if _NEGATION.search(segment):
        return "negated"
    after = text[end : end + 64].translate(_SEAL_MAP)
    if _CONTEXT.search(before[-256:]) or _TRAILING_BOUND.match(after):
        return "incomplete_context"
    if _PER_UNIT.match(after):
        return "per_unit_context"
    return None


def _supported_unit(point: Endpoint) -> bool:
    unit = point.unit
    if point.denominator and not known_unit(point.denominator):
        return False
    if unit is None or unit in _LABELS or known_unit(unit):
        return True
    return (
        count_unit_key(unit) is not None
        and point.value >= 0
        and point.value == point.value.to_integral_value()
    )


def _compare(point: Endpoint, claim: Endpoint) -> tuple[Status, str]:
    if point.currency != claim.currency:
        return Status.MISMATCH, "currency_conflict"
    if point.denominator != claim.denominator:
        return Status.MISMATCH, "denominator_conflict"
    value = point.value
    if point.unit != claim.unit:
        if not point.unit or not claim.unit:
            return Status.MISMATCH, "unit_conflict"
        count = count_unit_key(point.unit)
        if not count or count != count_unit_key(claim.unit):
            factor = scaled_factor(point.unit, claim.unit)
            if factor is None:
                return Status.MISMATCH, "unit_conflict"
            if value == 0 and factor != 1:
                return Status.INSUFFICIENT_EVIDENCE, "unconfirmed_scale"
            scaled = exact_product(value, factor)
            if scaled is None:
                return Status.UNSUPPORTED_INPUT, "inexact_conversion"
            value = scaled
    if value != claim.value:
        return Status.MISMATCH, "value_conflict"
    return Status.SUPPORTED, "matched"


def verify(source: str, claim: str) -> VerificationResult:
    """Compare one complete numerical claim. Never infer factual truth or an exchange rate."""
    if not isinstance(source, str) or not isinstance(claim, str):
        raise TypeError("source and claim must be strings")
    parsed = parse_interval(claim, len(claim) - len(claim.lstrip()), len(claim.rstrip()))
    if parsed is None:
        return VerificationResult(Status.UNSUPPORTED_INPUT, "invalid_claim", None, ())
    evidence = recognize(source)

    def result(status: Status, reason: str) -> VerificationResult:
        return VerificationResult(status, reason, parsed, evidence)

    if not all(_supported_unit(point) for point in parsed.endpoints):
        return result(Status.UNSUPPORTED_INPUT, "unsupported_claim_unit")
    if not evidence:
        return result(Status.INSUFFICIENT_EVIDENCE, "no_quantity")
    if len(evidence) > 1:
        return result(Status.AMBIGUOUS, "multiple_mentions")
    expr = evidence[0]
    if reason := _context_reason(source, expr):
        return result(Status.INSUFFICIENT_EVIDENCE, reason)
    if not all(_supported_unit(point) for point in expr.endpoints):
        return result(Status.UNSUPPORTED_INPUT, "unsupported_source_unit")
    if any(p.currency_token and not p.currency for p in expr.endpoints + parsed.endpoints):
        return result(Status.AMBIGUOUS, "unresolved_currency")
    if expr.operator != parsed.operator:
        return result(Status.MISMATCH, "operator_conflict")
    for point, expected in zip(expr.endpoints, parsed.endpoints, strict=True):
        status, reason = _compare(point, expected)
        if status != Status.SUPPORTED:
            return result(status, reason)
    return result(Status.SUPPORTED, "matched")
