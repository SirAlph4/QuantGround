"""Discover non-overlapping quantities without rewriting the source."""

import re

from .adapter import (
    _CODES,
    _NUMBER_WORDS,
    _ORDINAL_WORDS,
    _PREFIX,
    _QUALIFIER,
    _SCALE_WORDS,
    _UNITS,
    Endpoint,
    Expression,
)
from .adapter import recognize as parse_interval

__all__ = ["Endpoint", "Expression", "recognize"]

# Do not split decimal, grouping, fraction, sign or range punctuation into
# separate candidates. In particular a failed "1/3" must not expose "3".
_TOKEN = re.compile(r"""[^\s;:!?()[\]{}"“”‘’]+""")
_START = re.compile(r"[+\-−.0-9]|(?:minus|negative|half|a)\b", re.I)
_WORDS = _NUMBER_WORDS - _SCALE_WORDS
_PRECEDING = re.compile(rf"(?:[+\-−–—/±$€¥₹£]|\b(?:{_CODES}|Rs\.?)|\d[\w%]*\s+(?:\w+\s+)?to)\s*$")
_CONTINUATION = re.compile(
    r"^\s*(?:[/+±–—−-]|\d+/\d+|[A-Za-z][^\s/]*/|to\s+(?=[\d$€¥₹£])|"
    r"[$€¥₹£]|"
    r"(?i:(?:(?:U\.?S\.?|US|American|Australian|Canadian|Hong\s+Kong|Japanese|Chinese)\s+)?"
    r"(?:dollars?|euros?|yen|yuan)\b)|"
    rf"(?:{_CODES}|percent|million|billion|"
    r"trillion|hundred|thousand|crore|lakh)\b)"
)
_CONNECTORS = frozenset("and or in on at for from with is was are were of by then but".split())


def _starts(text: str, pos: int, token: str) -> bool:
    return bool(
        _START.match(text, pos)
        or _PREFIX.match(text, pos)
        or _QUALIFIER.match(text, pos)
        or token.lower().split("-")[0].rstrip(".,") in _WORDS
    )


def _ends(text: str, start: int) -> list[int]:
    """Try whole tokens only, stopping at sentence separators or the parser limit."""
    ends = []
    pos = start
    while match := _TOKEN.match(text, pos):
        if match.end() - start > 384:
            break
        token = match[0]
        end = match.end()
        if token.endswith((".", ",")) and token != "Rs.":
            if not token.endswith(("..", ",.", ".,")):
                ends.append(end - 1)
            break
        ends.append(end)
        pos = end
        while pos < len(text) and text[pos] in " \t":
            pos += 1
    return ends


def _discover(text: str, start: int) -> Expression | None:
    for end in reversed(_ends(text, start)):
        if end <= start:
            continue
        expr = parse_interval(text, start, end)
        if expr is None:
            continue
        unit = expr.endpoints[-1].unit
        if unit and unit not in _UNITS and unit.lower() in _CONNECTORS:
            continue
        # Never salvage a smaller, different number from a malformed phrase.
        tail = text[end : end + 64]
        if (
            _CONTINUATION.match(tail)
            or tail.strip().partition(" ")[0].rstrip(".,").lower() in _ORDINAL_WORDS
        ):
            return None
        return expr
    return None


def recognize(text: str) -> tuple[Expression, ...]:
    """Find complete expressions in reading order, retaining original character offsets."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    found = []
    pos = 0
    while token := _TOKEN.search(text, pos):
        start = token.start()
        pos = token.end()
        if not _starts(text, start, token[0]):
            continue
        if _PRECEDING.search(text[max(0, start - 64) : start]):
            continue
        expr = _discover(text, start)
        if expr is not None:
            found.append(expr)
            pos = expr.span[1]
    return tuple(found)
