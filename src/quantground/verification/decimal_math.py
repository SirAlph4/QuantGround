"""Exact financial and unit scaling, independent of the caller's Decimal context."""

from decimal import Context, Decimal, DecimalException, Inexact, InvalidOperation, Overflow, Rounded


def exact_product(value: Decimal, factor: Decimal) -> Decimal | None:
    if not value.is_finite() or not factor.is_finite():
        return None
    # The product cannot need more coefficient digits than both operands together.
    ctx = Context(
        prec=len(value.as_tuple().digits) + len(factor.as_tuple().digits),
        Emin=-999999,
        Emax=999999,
        clamp=0,
        traps=[InvalidOperation, Overflow, Inexact, Rounded],
    )
    try:
        return ctx.multiply(value, factor)
    except DecimalException:
        return None
