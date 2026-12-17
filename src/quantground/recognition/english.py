"""Adapted from Quantulum3's English grammar and spellout parser (see NOTICE, UPSTREAM.md)."""

import re
from decimal import Decimal
from fractions import Fraction

UNITS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = ["hundred", "thousand", "million", "billion", "trillion"]
DIGIT_WORDS = {word: str(digit) for digit, word in enumerate(UNITS[:10])}
DIGIT_WORDS["oh"] = "0"


def _numberwords() -> dict[str, tuple[int, int]]:
    """Quantulum3 regex.numberwords: integer scale and additive increment per token."""
    numwords = {}
    for idx, word in enumerate(UNITS):
        numwords[word] = (1, idx)
    for idx, word in enumerate(TENS):
        if word:
            numwords[word] = (1, idx * 10)
    for idx, word in enumerate(SCALES):
        numwords[word] = (10 ** (idx * 3 or 2), 0)
    return numwords


WORDS = _numberwords()
# Adapted digit_groups_regex: require full groups; allow Indic grouping only with INR.
NUMBER = re.compile(r"(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)")
INDIAN = re.compile(r"[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}(?:\.[0-9]+)?")
SCALE_POWER = {
    "thousand": 3,
    "million": 6,
    "billion": 9,
    "trillion": 12,
    "mn": 6,
    "mln": 6,
    "bn": 9,
    "bln": 9,
    "tn": 12,
    "trn": 12,
}
MONEY_POWER = {"k": 3, "K": 3, "M": 6, "m": 6, "MM": 6, "B": 9, "b": 9, "T": 12}
INR_POWER = {"lakh": 5, "lakhs": 5, "crore": 7, "crores": 7, "lakh crore": 12}
# Plural scale suffixes require an explicit coefficient and a separating
# space; they never license a bare or glued scale.
_PLURAL_SCALE = {"hundreds": 2, "thousands": 3, "millions": 6, "billions": 9, "trillions": 12}
_SCALE_POWERS = {"hundred": 2, "thousand": 3, "million": 6, "billion": 9, "trillion": 12}
_FRACTION = re.compile(r"(?:([0-9]+)[ \t]+([0-9]+)/([0-9]+)|([0-9]+)/([0-9]+))")
# Word-fraction denominators with terminating decimal expansions only.
_FRACTION_DENOMINATORS = {
    "half": 2,
    "halves": 2,
    "quarter": 4,
    "quarters": 4,
    "fourth": 4,
    "fourths": 4,
    "fifth": 5,
    "fifths": 5,
    "eighth": 8,
    "eighths": 8,
    "tenth": 10,
    "tenths": 10,
    "hundredth": 100,
    "hundredths": 100,
    "thousandth": 1000,
    "thousandths": 1000,
}
_EXPONENT = re.compile(r"((?:[0-9]{1,3}(?:,[0-9]{3})*|[0-9]+)(?:\.[0-9]+)?)[eE]([+-]?[0-9]{1,3})")
# num2words emits ", " as a group separator in spellouts ("one thousand,
# two hundred ..."). A single comma+space between letters is exactly a
# space; digit grouping commas sit between digits and never match the
# letter lookarounds, so NUMBER/INDIAN validation is untouched. Doubled
# commas ("one,, thousand") also never match and keep rejecting below.
_SPELLOUT_COMMA = re.compile(r"(?<=[A-Za-z]), (?=[A-Za-z])")


def _integer(words: list[str]) -> int | None:
    """Narrow extract_spellout_values to ordered, complete English cardinal groups."""
    if not words or words[-1] == "and":
        return None
    curr = result = 0
    ceiling = 10**15
    previous = ""
    for word in words:
        if word == "and":
            if previous not in SCALES:
                return None
        elif word in WORDS:
            scale, increment = WORDS[word]
            if scale == 1:
                if increment == 0 and len(words) != 1:
                    return None
                if previous in UNITS or (previous in TENS[2:] and increment >= 10):
                    return None
            elif scale == 100:
                # Explicit coefficient required; 10-99 word coefficients
                # ("fifteen hundred") only in initial position (result==0),
                # so composed forms like "two thousand fifteen hundred" reject.
                if (
                    previous not in UNITS
                    or curr == 0
                    or (curr >= 10 and (curr >= 100 or result != 0))
                ):
                    return None
            elif not curr or scale >= ceiling or previous == "and":
                return None
            curr = curr * scale + increment
            if scale > 100:
                result += curr
                curr = 0
                ceiling = scale
        else:
            return None
        previous = word
    return result + curr


def _bounded(value: Decimal) -> Decimal | None:
    """Adjusted-exponent bound [-308, 308]; zero passes regardless of adjusted()."""
    return value if value == 0 or -308 <= value.adjusted() <= 308 else None


def _fraction_value(match: re.Match[str], power: int) -> Decimal | None:
    """Exact terminating decimal fractions only (denominator factors subset of {2,5})."""
    whole_s, num_s, den_s, lone_num_s, lone_den_s = match.groups()
    if lone_num_s is not None:
        numerator, denominator = int(lone_num_s), int(lone_den_s)
        whole = 0
    else:
        whole, numerator, denominator = int(whole_s), int(num_s), int(den_s)
        if numerator >= denominator:  # mixed numbers must be proper
            return None
    if denominator == 0:
        return None
    value = Fraction(whole * denominator + numerator, denominator)
    return _terminating_decimal(value, power)


def _terminating_decimal(value: Fraction, power: int) -> Decimal | None:
    """Exact terminating decimal for ``value * 10**power``; ``None`` if non-terminating."""
    num, den = value.numerator, value.denominator
    twos = fives = 0
    while den % 2 == 0:
        den //= 2
        twos += 1
    while den % 5 == 0:
        den //= 5
        fives += 1
    if den != 1:  # non-terminating: never round through Decimal context
        return None
    exponent = max(twos, fives)
    scaled = num * (2 ** (exponent - twos)) * (5 ** (exponent - fives))
    result = Decimal(f"{scaled}e{power - exponent}")
    return _bounded(result)


def _split_scale_suffix(token: str, money_marker: str | None) -> tuple[str, int, bool]:
    match = re.fullmatch(r"(.+?)([ \t]*)([a-zA-Z]+(?: crore)?)", token)
    if not match:
        return token, 0, False
    prefix, space, suffix = match.groups()
    key = suffix.lower()
    # Digit-hyphen-scale ("284-billion"): license only for NUMBER or INR INDIAN base.
    hyphen_base = prefix[:-1] if not space and prefix.endswith("-") else None
    hyphen_digit = hyphen_base is not None and (
        NUMBER.fullmatch(hyphen_base) is not None
        or (money_marker == "INR" and INDIAN.fullmatch(hyphen_base) is not None)
    )
    if not space and money_marker and suffix in MONEY_POWER and prefix[-1] in "0123456789":
        return prefix, MONEY_POWER[suffix], False
    if (
        key in SCALE_POWER
        and (space or prefix[-1] in "0123456789" or hyphen_digit)
        and not (key in SCALES and set(prefix.lower().split()) & set(SCALES[1:]))
    ):
        return (hyphen_base or prefix), SCALE_POWER[key], False
    if key in _PLURAL_SCALE and space and not set(prefix.lower().split()) & set(SCALES[1:]):
        return prefix, _PLURAL_SCALE[key], True
    if money_marker in ("INR", "Rs", "Rs.") and key in INR_POWER and (space or hyphen_digit):
        return (hyphen_base or prefix), INR_POWER[key], False
    return token, 0, False


def _parse_half_words(
    words: list[str], power: int, plural_applied: bool
) -> tuple[bool, Decimal | None]:
    if words[:2] == ["half", "a"]:
        rest = words[2:]
        total: int | None = None
        if len(rest) == 1 and rest[0] in _SCALE_POWERS and power == 0:
            total = _SCALE_POWERS[rest[0]]
        elif not rest and power > 0 and not plural_applied:
            total = power
        return True, (_bounded(Decimal(f"5e{total - 1}")) if total is not None else None)
    if words == ["half"]:
        return True, (None if plural_applied else _bounded(Decimal(f"5e{power - 1}")))
    if power == 0 and len(words) == 2 and words[0] == "half" and words[1] in _SCALE_POWERS:
        return True, _bounded(Decimal(f"5e{_SCALE_POWERS[words[1]] - 1}"))

    trailing_words: list[str] | None = None
    trailing_power = power
    if words[-2:] == ["a", "half"]:
        trailing_words = words[:-2]
    elif (
        power == 0
        and len(words) >= 3
        and words[-3:-1] == ["a", "half"]
        and words[-1] in _SCALE_POWERS
    ):
        trailing_words = words[:-3]
        trailing_power = _SCALE_POWERS[words[-1]]
    if trailing_words is None:
        return False, None
    if trailing_power and plural_applied:
        return True, None
    leading = (
        trailing_words[:-1] if trailing_words and trailing_words[-1] == "and" else trailing_words
    )
    if not leading:
        return True, None
    if len(leading) >= 2 and leading[0] == "a" and leading[1] in SCALES:
        leading = ["one", *leading[1:]]
    if trailing_power and set(leading) & set(SCALES[1:]):
        return True, None
    leading_integer = _integer(leading)
    if leading_integer is None:
        return True, None
    return True, _bounded(Decimal(f"{10 * leading_integer + 5}e{trailing_power - 1}"))


def _parse_word_fraction(
    words: list[str], power: int, plural_applied: bool
) -> tuple[bool, Decimal | None]:
    fraction_words: list[str] | None = None
    fraction_power = power
    denominator_word: str | None = None
    if len(words) >= 2 and words[-1] in _FRACTION_DENOMINATORS:
        fraction_words = words[:-1]
        denominator_word = words[-1]
    elif (
        power == 0
        and len(words) >= 3
        and words[-2] in _FRACTION_DENOMINATORS
        and words[-1] in _SCALE_POWERS
    ):
        fraction_words = words[:-2]
        fraction_power = _SCALE_POWERS[words[-1]]
        denominator_word = words[-2]
    if fraction_words is None or denominator_word is None:
        return False, None
    if plural_applied or (fraction_power and set(fraction_words) & set(SCALES[1:])):
        return True, None
    numerator = _integer(fraction_words)
    if numerator is None:
        return True, None
    return True, _terminating_decimal(
        Fraction(numerator, _FRACTION_DENOMINATORS[denominator_word]),
        fraction_power,
    )


def _parse_spellout(base: str, power: int, plural_applied: bool) -> Decimal | None:
    if not re.fullmatch(r"[a-zA-Z]+(?:[ -][a-zA-Z]+)*", base):
        return None
    whole, point, tail = base.lower().partition(" point ")
    words = whole.replace("-", " ").split()
    if not point:
        matched, value = _parse_half_words(words, power, plural_applied)
        if matched:
            return value
        matched, value = _parse_word_fraction(words, power, plural_applied)
        if matched:
            return value
    if words == ["a"] and power > 0 and not plural_applied:
        words = ["one"]
    elif len(words) >= 2 and words[0] == "a" and words[1] in SCALES and power == 0:
        words[0] = "one"
    integer = _integer(words)
    if integer is None or (power and set(words) & set(SCALES[1:])):
        return None
    literal = str(integer)
    if point:
        digits = tail.split()
        if not digits or any(word not in DIGIT_WORDS for word in digits):
            return None
        literal += "." + "".join(DIGIT_WORDS[word] for word in digits)
    return _bounded(Decimal(f"{literal}e{power}"))


def magnitude(token: str, money_marker: str | None) -> Decimal | None:
    """Read one unsigned token exactly. Never round through float or Decimal context.

    Digit-hundred policy: any exact NUMBER coefficient ("15 hundred", "5.5 hundred")
    scales by 100, mirroring digit-thousand forms. Word-form coefficients are
    governed by _integer (explicit 1-99 in initial position), so "fifteen
    hundred" accepts while "zero hundred" and composed forms reject.
    """
    if not token or len(token) > 384:
        return None
    token = _SPELLOUT_COMMA.sub(" ", token)
    base, power, plural_applied = _split_scale_suffix(token, money_marker)
    if NUMBER.fullmatch(base) or (money_marker == "INR" and INDIAN.fullmatch(base)):
        literal = base.replace(",", "")
    elif power == 0 and (exp_match := _EXPONENT.fullmatch(base)):
        return _bounded(Decimal(f"{exp_match[1].replace(',', '')}e{int(exp_match[2])}"))
    elif fraction := _FRACTION.fullmatch(base):
        return _fraction_value(fraction, power)
    elif hundred := re.fullmatch(rf"({NUMBER.pattern})[ \t]+hundred", base, re.I):
        literal = hundred[1].replace(",", "")
        power += 2
    else:
        return _parse_spellout(base, power, plural_applied)
    return _bounded(Decimal(f"{literal}e{power}"))
