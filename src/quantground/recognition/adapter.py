"""Recognize complete cited expressions. No implied FX, conversions or fact decisions."""

import re
from dataclasses import dataclass
from decimal import Decimal

from .english import DIGIT_WORDS, SCALES, TENS, UNITS, magnitude

_CURRENCIES = {
    "US$": "USD",
    "US $": "USD",
    "A$": "AUD",
    "AU$": "AUD",
    "AU $": "AUD",
    "CA$": "CAD",
    "CA $": "CAD",
    "C$": "CAD",
    "HK$": "HKD",
    "HK $": "HKD",
    "RMB": "CNY",
    "₹": "INR",
    "€": "EUR",
    # Rs/Rs. license INR-scale magnitudes (lakh/crore) but do not
    # establish INR currency (Rs also denotes PKR/NPR): currency None.
    "Rs": None,
    "Rs.": None,
    "$": None,
    "¥": None,
    "£": None,
}
_CODES = r"USD|AUD|CAD|HKD|EUR|INR|JPY|CNY|GBP|CHF|RMB"
_PREFIX = re.compile(
    rf"(?:US[ \t]+\$|AU[ \t]+\$|CA[ \t]+\$|HK[ \t]+\$|US\$|AU?\$|CA\$|C\$|HK\$"
    rf"|Rs\.?|[₹€$¥£]|{_CODES})[ \t]*"
)
_SUFFIX = re.compile(rf"[ \t]+({_CODES})$")
# An explicit marker and a trailing noun must agree.
_CURRENCY_NOUN_CODES = {
    "dollar": frozenset({"USD", "AUD", "CAD", "HKD"}),
    "dollars": frozenset({"USD", "AUD", "CAD", "HKD"}),
    "euro": frozenset({"EUR"}),
    "euros": frozenset({"EUR"}),
    "yen": frozenset({"JPY"}),
    "yuan": frozenset({"CNY"}),
}
_CURRENCY_NOUN = re.compile(r"[ \t]+(dollars?|euros?|yen|yuan)$")
_AMBIGUOUS_TOKEN_CODES = {
    "$": _CURRENCY_NOUN_CODES["dollars"],
    "¥": frozenset({"JPY", "CNY"}),
}
_QUALIFIERS = {
    "in excess of": "gt",
    "under": "lt",
    "approximately": "approx",
    "about": "approx",
    "around": "approx",
    "close to": "approx",
    "roughly": "approx",
    "nearly": "approx",
    "at least": "gte",
    "more than": "gt",
    "over": "gt",
    "up to": "lte",
    "at most": "lte",
    "less than": "lt",
    "fewer than": "lt",
    ">=": "gte",
    "<=": "lte",
    "≥": "gte",
    "≤": "lte",
    ">": "gt",
    "<": "lt",
    "~": "approx",
    "≈": "approx",
}
_QUALIFIER = re.compile(
    "("
    + "|".join(re.escape(k) + (r"\b" if k.isalpha() or " " in k else "") for k in _QUALIFIERS)
    + r")[ \t]*",
    re.I | re.ASCII,
)
_PHYSICAL = {
    "W",
    "kW",
    "MW",
    "GW",
    "Wh",
    "kWh",
    "MWh",
    "GWh",
    "TWh",
    "kg",
    "t",
    "t/yr",
    "m³",
    "m³/yr",
    "m²",
    "Gb/s",
    "Tb/s",
    "GB/s",
    "FLOPS",
}
_ALIASES = {
    "megawatt": "MW",
    "megawatts": "MW",
    "gigawatt": "GW",
    "gigawatts": "GW",
    "kilowatt": "kW",
    "kilowatts": "kW",
    "tonnes": "t",
    "tonne": "t",
    "tonnes/year": "t/yr",
    "tonnes per year": "t/yr",
    "tonnes/yr": "t/yr",
    "tonne/yr": "t/yr",
    "tonne per year": "t/yr",
    "t per year": "t/yr",
    "t / yr": "t/yr",
    "percent": "%",
    "per cent": "%",
    "pc": "%",
    "pct": "%",
    "percentage": "%",
    "Percent": "%",
    "PERCENT": "%",
    "Percentage": "%",
    "percentage points": "pp",
    "percentage point": "pp",
    "percentage-points": "pp",
    "percentage-point": "pp",
    "basis points": "bp",
    "basis point": "bp",
    "basis-point": "bp",
    "bps": "bp",
    "times earnings": "times earnings",
    "times": "times",
    "\u00d7": "times",
    "x": "times",
}
COUNT_UNITS = frozenset(
    {
        "analysts",
        "convenience stores",
        "stores",
        "employees",
        "workers",
        "people",
        "companies",
        "GPUs",
        "servers",
        "chips",
        "data centers",
        "shares",
        "customers",
        "jobs",
        "sites",
        "subscribers",
        "users",
        "ETFs",
        "campuses",
        "fabs",
        "economies",
        "acquisitions",
        "stocks",
        "holdings",
    }
)
COUNT_UNIT_ALIASES = {
    "analyst": "analysts",
    "convenience store": "convenience stores",
    "store": "stores",
    "employee": "employees",
    "worker": "workers",
    "person": "people",
    "company": "companies",
    "GPU": "GPUs",
    "server": "servers",
    "chip": "chips",
    "data center": "data centers",
    "data centre": "data centers",
    "share": "shares",
    "customer": "customers",
    "job": "jobs",
    "site": "sites",
    "subscriber": "subscribers",
    "user": "users",
    "ETF": "ETFs",
    "campus": "campuses",
    "fab": "fabs",
    "economy": "economies",
    "acquisition": "acquisitions",
    "stock": "stocks",
    "holding": "holdings",
}
# British plural surface for the same canonical count unit.
COUNT_UNIT_ALIASES["data centres"] = "data centers"
# Sentence-initial (title-case) variants of lowercase count nouns only.
# Case-sensitive technical symbols (GPU/GPUs, MW, Gb/s) are untouched:
# all-caps and lowercase-acronym forms keep rejecting.
for _surface, _canonical in list(COUNT_UNIT_ALIASES.items()):
    if _surface.islower():
        COUNT_UNIT_ALIASES.setdefault(_surface.title(), _canonical)
for _surface in COUNT_UNITS:
    if _surface.islower() and _surface not in COUNT_UNIT_ALIASES:
        COUNT_UNIT_ALIASES[_surface.title()] = _surface
del _surface, _canonical


def _singularized_count(token: str) -> str:
    if token.endswith("ies") and len(token) > 3:
        return token[:-3] + "y"
    if token.endswith("es") and token[:-2].endswith(("s", "x", "z", "ch", "sh")):
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def count_unit_key(token: str | None) -> str | None:
    """Closed canonical key for count units; symmetric only within the exact vocab.

    Exact ``COUNT_UNIT_ALIASES``/``COUNT_UNITS`` lookup runs first, preserving
    case-sensitive acronyms (``GPU``/``GPUs``); a token is never lowercased to
    resolve into the vocab (titlecase alias keys already hit exactly above).
    An unseen lowercase token may resolve only when its singularized form
    lands in the vocab (the existing path above); doubled-plural typos such
    as ``analystss``/``companiess`` singularize outside the vocab and reject.
    Every other token -- unknown physical/currency/open-noun tokens included
    -- maps to ``None``, as do ``None`` and blank tokens. A non-``None`` key
    is therefore always a ``COUNT_UNITS`` member.

    Recognition can retain an unrecognized noun without allowing it
    to establish a unit match during verification.
    """
    if token is None or not token.strip():
        return None
    if token in COUNT_UNIT_ALIASES:
        return COUNT_UNIT_ALIASES[token]
    if token in COUNT_UNITS:
        return token
    if token == token.lower():
        # 'peoples' (ethnic groups) is not the plural of 'people' (persons);
        # singularizing it would falsely resolve to the 'people' count key.
        if token == "peoples":
            return None
        singularized = _singularized_count(token)
        if singularized in COUNT_UNIT_ALIASES:
            return COUNT_UNIT_ALIASES[singularized]
        if singularized in COUNT_UNITS:
            return singularized
    return None


_UNITS = _PHYSICAL | COUNT_UNITS | COUNT_UNIT_ALIASES.keys() | _ALIASES.keys() | {"%", "pp", "bp"}
_UNIT = re.compile(
    r"(?P<join>[ \t]+per[ \t]+|[ \t]*/[ \t]*|[ \t]+|-|(?<=[0-9]))"
    r"(?P<unit>" + "|".join(map(re.escape, sorted(_UNITS, key=lambda x: (-len(x), x)))) + r")$"
)
_CURRENCY_AHEAD = rf"-?(?:[0-9]|(?:US\$|AU?\$|CA\$|C\$|HK\$|[₹€$¥£]|{_CODES})[ \t]*[0-9])"
_RANGE = re.compile(
    r"[ \t]+to[ \t]+|[ \t]*[\u2013\u2014][ \t]*|(?<=[0-9])-(?=-?[0-9])|[ \t]+-[ \t]+"
    rf"|(?<![0-9][eE])(?<=[\w%])[ \t]*-[ \t]*(?={_CURRENCY_AHEAD})"
    r"|(?<=[0-9])[ \t]*\u2212[ \t]*(?=[0-9])"
)


@dataclass(frozen=True)
class Endpoint:
    """A normalized value and its original half-open character interval."""

    span: tuple[int, int]
    value: Decimal
    currency_token: str | None
    currency: str | None
    unit: str | None
    denominator: str | None
    explicit_scale: bool = False


@dataclass(frozen=True)
class Expression:
    """One expression with an operator and one or two ordered endpoints."""

    span: tuple[int, int]
    operator: str
    endpoints: tuple[Endpoint, ...]


_SCALE_WORDS = frozenset(
    {
        "hundred",
        "thousand",
        "million",
        "billion",
        "trillion",
        "mn",
        "mln",
        "bn",
        "bln",
        "tn",
        "trn",
        "lakh",
        "lakhs",
        "crore",
        "crores",
        "hundreds",
        "thousands",
        "millions",
        "billions",
        "trillions",
    }
)
_GLUED_SCALE = re.compile(r"[0-9](?:mn|bn|tn|trn|MM|k|K|M|m|B|b|T)$")
_FUNCTION_WORDS = frozenset(
    {"per", "a", "an", "the", "of", "to", "and", "or", "ago", "old", "each", "every"}
)
_NUMBER_WORDS = (
    frozenset(UNITS) | frozenset(TENS) | frozenset(SCALES) | frozenset(DIGIT_WORDS)
) - {""}
_UNKNOWN_UNIT = re.compile(
    r"^(?P<prefix>.+?)(?P<join>[ \t]+|(?<=[0-9]))(?P<unit>[A-Za-z][A-Za-z-]*)$"
)
_GLUED_SCALE_TOKENS = frozenset({"k", "K", "M", "m", "B", "b", "T", "MM"})
_CURRENCY_CODES_LOWER = frozenset(code.lower() for code in _CODES.split("|"))
_ORDINAL_WORDS = frozenset(
    {
        "first",
        # "second" deliberately absent: legitimate time unit ("one
        # second" captures as a duration); "second quarter" still
        # rejects because the candidate prefix has no magnitude.
        "third",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
        "ninth",
        "tenth",
        "eleventh",
        "twelfth",
        "thirteenth",
        "fourteenth",
        "fifteenth",
        "sixteenth",
        "seventeenth",
        "eighteenth",
        "nineteenth",
        "twentieth",
        "thirtieth",
        "fortieth",
        "fiftieth",
        "sixtieth",
        "seventieth",
        "eightieth",
        "ninetieth",
        "hundredth",
        "thousandth",
        "millionth",
        # Plural fraction ordinals ("two thirds"); "seconds" deliberately
        # absent (legitimate time unit, not a fraction denominator here).
        "thirds",
        "fourths",
        "fifths",
        "sixths",
        "sevenths",
        "eighths",
        "ninths",
        "tenths",
        "twentieths",
        "hundredths",
        "thousandths",
    }
)
_CAPTURE_BLOCKED_COMPONENTS = (
    _FUNCTION_WORDS | _SCALE_WORDS | _NUMBER_WORDS | _CURRENCY_CODES_LOWER | _ORDINAL_WORDS
)
_KNOWN_UNIT_LOWER = frozenset(unit.lower() for unit in _UNITS)
_POISON_PREFIXES = _UNITS | _PHYSICAL | _SCALE_WORDS


def _explicit_scale(text: str) -> bool:
    return bool(_GLUED_SCALE.search(text.strip())) or bool(
        set(re.findall(r"[a-z]+", text.lower())) & _SCALE_WORDS
    )


def _endpoint(source: str, start: int, end: int) -> Endpoint | None:
    text = source[start:end]
    negative = text.startswith(("-", "\u2212")) or text.lower().startswith(("minus ", "negative "))
    text = re.sub(r"^(?:[-\u2212+]|minus |negative )", "", text, flags=re.I)
    if len(text) > 1 and text[-1] in ".,;:)":
        text = text[:-1]
        if text[-1] in ".,;:)":
            return None
    noun = _CURRENCY_NOUN.search(text)
    noun_text = text
    if noun:
        text = text[: noun.start()]
    prefix = _PREFIX.match(text)
    suffix = _SUFFIX.search(text)
    if prefix and suffix:
        return None
    token = None
    if prefix:
        token = " ".join(prefix[0].split())
        text = text[prefix.end() :]
    elif suffix:
        token = suffix[1]
        text = text[: suffix.start()]
    elif infix := re.search(rf"[ \t]+({_CODES})(?=[ \t]*(?:/|\bper\b))", text):
        # Infix code (``80 EUR/t``): strip only the code, keep the slash/per
        # denominator for the unit branch below. Space before the code is
        # required, mirroring the suffix path (glued ``80EUR/t`` rejects).
        token = infix[1]
        text = text[: infix.start()] + text[infix.end() :]
    currency = _CURRENCIES.get(token, token) if token else None
    # Rs token itself is passed as the magnitude marker below: english
    # licenses lakh/crore powers for Rs markers while currency stays
    # None here (see _CURRENCIES note; Indic grouping stays INR-only).
    if noun and token is None:
        # Bare trailing noun. Singleton nouns denoting exactly one
        # currency (euros/yen/yuan) set currency
        # with the noun stripped; qualified forms strip their agreeing
        # adjective (Japanese yen / Chinese yuan) and reject a
        # mismatched qualifier. Ambiguous nouns (dollars) restore the
        # full text so existing unit capture applies unchanged — a bare
        # noun alone never resolves a multi-currency name.
        _singleton = {"euro": "EUR", "euros": "EUR", "yen": "JPY", "yuan": "CNY"}
        _noun_word = noun[1].lower()
        if _noun_word in _singleton:
            _qualifier = {"yen": "japanese", "yuan": "chinese"}.get(_noun_word)
            _stripped = text.rstrip()
            if _qualifier and _stripped.lower().endswith(_qualifier):
                text = _stripped[: -len(_qualifier)].rstrip()
            elif _qualifier and re.search(r"\b(japanese|chinese)\s*$", _stripped, re.I):
                return None  # mismatched qualifier: fail closed
            currency = _singleton[_noun_word]
        else:
            text = noun_text
    elif noun:
        possible = {currency} if currency else _AMBIGUOUS_TOKEN_CODES.get(token or "", frozenset())
        if not (_CURRENCY_NOUN_CODES[noun[1]] & possible):
            return None  # noun/marker conflict: no fire (dual-marker precedent)
        if "/" in text or re.search(r"[ \t]per[ \t]", text):
            return None  # noun after a denominator never fires
    unit = denominator = None
    u = _UNIT.search(text)
    if u:
        symbol = COUNT_UNIT_ALIASES.get(u["unit"], _ALIASES.get(u["unit"], u["unit"]))
        if u["join"].strip() in {"/", "per"}:
            if not token or symbol not in _PHYSICAL:
                return None
            denominator = symbol
        elif token or (not u["join"] and u["unit"] in (COUNT_UNITS | COUNT_UNIT_ALIASES.keys())):
            return None
        else:
            unit = symbol
        text = text[: u.start()]
    # A monetary marker can license a glued scale even when its ISO code is unknown.
    value = magnitude(text, currency or token)
    if value is None and u is None and (unknown := _UNKNOWN_UNIT.match(text)):
        # Magnitude-first above: glued scales ($5b, US$2.5bn) keep their full
        # magnitude and never reach this fallback. The fallback also keeps
        # the currency+unit rejection: a monetary token never gains a unit.
        captured = unknown["unit"]
        glued = unknown["join"] == ""
        if (
            token is None
            and len(captured) <= 32
            and not captured.endswith("-")
            and not (glued and captured in _GLUED_SCALE_TOKENS)
            and not (
                glued
                and any(
                    captured.startswith(entry) and captured != entry for entry in _POISON_PREFIXES
                )
            )
            and captured.lower() not in _KNOWN_UNIT_LOWER
            and _singularized_count(captured.lower()) not in _SCALE_WORDS
            and not any(
                captured.lower().startswith(entry) and captured.lower() != entry
                for entry in _SCALE_WORDS
            )
            and not any(
                component in _CAPTURE_BLOCKED_COMPONENTS
                for component in captured.lower().split("-")
                if component
            )
        ):
            text = unknown["prefix"]
            value = magnitude(text, currency or token)
            unit = captured
    if value is None:
        return None
    if negative:
        value = value.copy_negate()
    return Endpoint(
        (start, end),
        value,
        token,
        currency,
        unit,
        denominator,
        explicit_scale=_explicit_scale(text),
    )


def recognize(source: str, start: int = 0, end: int | None = None) -> Expression | None:
    """Parse only the specified interval, keeping original code-point offsets for both ends."""
    end = len(source) if end is None else end
    if type(start) is not int or type(end) is not int:
        return None
    if not 0 <= start < end <= len(source) or end - start > 384:
        return None
    pos = start
    operator = "eq"
    if qualifier := _QUALIFIER.match(source, pos, end):
        operator = _QUALIFIERS[qualifier[1].lower()]
        pos = qualifier.end()
    if separator := _RANGE.search(source, pos, end):
        if operator != "eq":
            return None
        left = _endpoint(source, pos, separator.start())
        right = _endpoint(source, separator.end(), end)
        if left is None or right is None:
            return None
        # Never inherit an explicit scale from one endpoint to the other.
        if left.explicit_scale != right.explicit_scale:
            return None
        return Expression((start, end), "range", (left, right))
    point = _endpoint(source, pos, end)
    return Expression((start, end), operator, (point,)) if point else None
