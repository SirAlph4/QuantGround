# Upstream sources

QuantGround's English number grammar and selected regression cases adapt
[Quantulum3 0.12.0](https://github.com/nielstron/quantulum3/tree/da05d4c33b5f7b7af7acf9f2232fed1b7fbb2c29)
under MIT. The copyright and permission notice is reproduced in `NOTICE`.

The original inputs were matched by SHA-256 to that commit:

- `quantulum3/regex.py`, `quantulum3/_lang/en_US/regex.py` and
  `quantulum3/_lang/en_US/parser.py` → `src/quantground/recognition/english.py`.
  Number words, grouping and the spellout accumulator were adapted to
  reject incomplete groups and construct exact decimal values.
- `quantulum3/_lang/en_US/tests/extract_spellout_values.py` and
  `quantulum3/tests/test_parse_ranges.py` → selected cases in `tests/test_parser.py`.

No upstream classifier, training data or runtime Quantulum3 package is included.
Pint supplies its own unit definitions as an installed dependency.
