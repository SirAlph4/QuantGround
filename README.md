# QuantGround

**Deterministic numerical grounding and evidence verification for NLP, RAG and LLM pipelines.**

QuantGround recognizes numerical expressions in text, normalizes them exactly, and
checks whether a short passage supports a numerical claim. It runs offline with no
model, GPU or API key, and has one runtime dependency (Pint).

## Why

Extraction libraries such as GLiNER, spaCy and Quantulum3 can tell you a number
exists. They do not answer whether a given expression agrees with the evidence.
Given:

> The facility has a capacity of 1.5 GW.

| Claim | Result |
| --- | --- |
| `1500 MW` | `SUPPORTED` |
| `150 MW` | `MISMATCH` |
| `1.5 MWh` | `MISMATCH` |

QuantGround checks values, scales, units, currencies and qualifiers deterministically.
It verifies numerical evidence, not the semantic truth of a statement.

## Install

Python 3.12–3.14.

```shell
pip install quantground
# or
uv add quantground
```

## Quick start

```python
from quantground import verify

assert verify("The facility has a capacity of 1.5 GW.", "1500 MW").status == "SUPPORTED"
assert verify("The facility has a capacity of 1.5 GW.", "150 MW").status == "MISMATCH"
assert verify("It cost $40.", "USD 40").status == "SUPPORTED"
assert verify("It cost 40 Canadian dollars.", "USD 40").status == "MISMATCH"
assert verify("We did not spend EUR 20.", "EUR 20").status == "INSUFFICIENT_EVIDENCE"
```

```python
from decimal import Decimal
from quantground import recognize

text = "The company committed US$2.5 billion."
(amount,) = recognize(text)
start, end = amount.span

assert text[start:end] == "US$2.5 billion"
assert amount.endpoints[0].value == Decimal("2500000000")
assert amount.endpoints[0].currency == "USD"
```

## Where it fits

Use QuantGround for the numerical step beside your existing extraction and
generation layers:

```
source text ─┬─> semantic extraction ─> evidence association ─┐
             └─> quantground.recognize ───────────────────────┤
                                                              v
LLM output ─> numerical claim ──────────────────> quantground.verify(source, claim)
                                                          │
                                                          v
                                                  status + reason
```

The host application decides which passage is evidence for which claim. QuantGround
does not link entities, dates or events, and does not replace GLiNER, spaCy or
Quantulum3; it sits beside them.

## API

`recognize(text)` returns a tuple of non-overlapping expressions in reading order, or
`()` if none are found. `span` is a half-open pair of offsets into the original text.
Each expression has an `operator` and one endpoint, or two ordered endpoints for a
range. Endpoints carry `value` (`Decimal`), `unit`, `currency_token`, `currency`,
`denominator` and `span`.

`verify(source, claim)` expects **one complete numerical expression** as the claim,
not a sentence, plus a short passage about one quantity. The result carries `status`,
a machine-readable `reason`, the parsed `claim` and candidate `evidence`.

| Status | Meaning |
| --- | --- |
| `SUPPORTED` | A single compatible mention matches, including its qualifier. |
| `MISMATCH` | Value, operator, currency, unit or denominator differs. |
| `AMBIGUOUS` | Evidence is not unique, or a currency marker is unresolved. |
| `INSUFFICIENT_EVIDENCE` | No usable mention, including negated evidence. |
| `UNSUPPORTED_INPUT` | The claim or comparison is outside the supported grammar. |

Handle each status explicitly; a non-`SUPPORTED` result is not always a false claim.

## Guarantees and limits

- **Deterministic.** Same input, same result. No model inference, no network at runtime.
- **Exact.** `Decimal` arithmetic throughout. Unit factors come from Pint and are
  accepted only when exactly `1`, `1000` or `0.001` for allowlisted pairs.
- **Traceable.** Every expression keeps its original character offsets.
- **Currency.** Bare `$`, `dollar` and `dollars` default to USD
  (`Endpoint.currency_defaulted` is true). Explicit codes, markers and qualifiers
  such as `$5 CAD`, `S$5` and `5 New Zealand dollars` take precedence.
  A numerical match does not verify a payment or transaction.

QuantGround does **not** do full semantic fact-checking, currency exchange, temporal
reasoning, entity linking or tolerance inference. It does not round non-terminating
fractions. A range does not prove a value inside it. Expressions are capped at 384
characters and negation detection reads nearby words only. Recognition covers
English digits and number words, percentages and basis points, millions/billions and
INR lakh/crore, and a fixed allowlist of compatible units.

## License and issues

Original QuantGround contributions are [AGPL-3.0-only](LICENSE). English grammar and
test cases are adapted from [Quantulum3](https://github.com/nielstron/quantulum3)
under MIT; see [NOTICE](NOTICE) and [UPSTREAM.md](UPSTREAM.md).

Report issues with your Python and package versions and a small synthetic example.
Do not include private source text.
