# QuantGround

QuantGround checks whether text supports a numerical expression. It does not
establish the truth of a sentence or that an event occurred. It works offline
after installation, without models or external services.

## Install

Python 3.12–3.14. Choose one:

```shell
pip install quantground
uv add quantground
```

## Quick start

```python
from decimal import Decimal
from quantground import recognize, verify

text = "The company committed US$2.5 billion."
(amount,) = recognize(text)
start, end = amount.span
assert text[start:end] == "US$2.5 billion"
assert amount.endpoints[0].value == Decimal("2500000000")
assert amount.endpoints[0].currency == "USD"

result = verify(source=text, claim="USD 2,500 million")
assert result.status == "SUPPORTED"
assert result.evidence == (amount,)
```

```python
from quantground import verify

assert verify("Capacity is 1.5 GW.", "1500 MW").status == "SUPPORTED"
assert verify("Capacity is about 5 MW.", "5 MW").status == "MISMATCH"
assert verify("It cost $40.", "USD 40").status == "AMBIGUOUS"
assert verify("We did not spend EUR 20.", "EUR 20").status == "INSUFFICIENT_EVIDENCE"
```

## API

`recognize(text)` returns a tuple of non-overlapping expressions in reading
order, or `()` if none are recognized. `span` is a half-open pair of Python
string offsets into the original text. Each expression has an `operator` and
one endpoint, or two ordered endpoints for a range. Endpoints carry `value`
(`Decimal`), `unit`, `currency_token`, `currency`, `denominator` and `span`.

`verify(source, claim)` expects **one complete numerical expression** as the
claim, not a sentence. The result contains `status`, a machine-readable
`reason`, the parsed `claim` and candidate `evidence`. Use a short passage
about one quantity. The verifier does not resolve subjects, dates or events.

| Status | Meaning |
| --- | --- |
| `SUPPORTED` | A single compatible mention matches, including its qualifier. |
| `MISMATCH` | The value, operator, currency, unit or denominator differs. |
| `AMBIGUOUS` | Evidence is not unique or a currency marker is unresolved. |
| `INSUFFICIENT_EVIDENCE` | No usable mention, including negated evidence. |
| `UNSUPPORTED_INPUT` | The claim or comparison is outside the supported grammar. |

## Scope and limits

- English digits and number words, grouped decimals, terminating fractions,
  scientific notation, percentages, basis points, millions/billions and
  INR lakh/crore. No rounding of non-terminating fractions.
- Explicit currency codes and markers such as `US$` and `€`. `$` alone
  does not mean USD. No exchange rates or implied currencies.
- Selected unit pairs such as GW/MW, MWh/kWh and t/kg use exact factors
  from Pint. Power and energy differ. Per-unit prices are not totals.
- Bounds and approximations must agree; no tolerance is inferred. A range
  does not prove a specific value inside it. No missing scale is inferred.
- Discovery is conservative, not a general language parser. Expressions
  are limited to 384 characters. Unsupported phrasing can be missed.
  Negation checks use nearby words, not full grammatical analysis.

## License and issues

Original QuantGround contributions: [AGPL-3.0-only](LICENSE). Thanks to
[Quantulum3](https://github.com/nielstron/quantulum3) for the English grammar
and test cases adapted under MIT. See [NOTICE](NOTICE) and [UPSTREAM.md](UPSTREAM.md).

[Report an issue](https://github.com/SirAlph4/QuantGround/issues) with your
Python and package versions, a small synthetic example, and expected versus
actual output. Do not include private source text.
