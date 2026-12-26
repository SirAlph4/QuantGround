# Changelog

## 0.3.0

- Default unqualified dollars to USD. Retain the source span and expose
  `Endpoint.currency_defaulted`. Recognize qualified dollar amounts including
  SGD and NZD. Reject conflicting currency markers rather than matching a shorter span.

## 0.2.0

- Restore ambiguous trailing currency nouns as unresolved unit captures, so
  `5 million dollars` keeps `unit="dollars"` and no currency, matching the
  behaviour the library was extracted from.
- Expose the physical-unit matching surface: `same_unit_name`,
  `scaled_unit_match`, `identity_unit_match`, `registry_units`, and a
  `scaled_factor` that rejects non-string operands instead of raising.
- Add `tests/test_currency_nouns.py` and `tests/test_physical_units.py`.

## 0.1.0

- Recognize English quantities with exact decimal values and source offsets.
- Verify one numerical expression against text, with explicit ambiguity,
  qualifier, currency, denominator and physical-unit checks.
