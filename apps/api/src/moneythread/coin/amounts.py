"""Which dollar amounts in an answer Coin was never given. No model, no database."""

import re
from collections.abc import Iterator
from decimal import Decimal

_NUMBER = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
_THOUSANDS = r"(\s?[kK]\b)?"
_DOLLARS = re.compile(r"\$\s?" + _NUMBER + _THOUSANDS)
_ANY_NUMBER = re.compile(_NUMBER + _THOUSANDS)


def in_text(text: str) -> set[Decimal]:
    """Every dollar amount in it, without its sign: $12 and $12.00 are the same amount."""
    return {amount for _, amount in _read(_DOLLARS, text)}


def typed(text: str) -> set[Decimal]:
    """Every number he wrote: "a 900 dollar flight" comes back from Coin as $900."""
    return {amount for _, amount in _read(_ANY_NUMBER, text)}


def unmatched(answer: str, given: set[Decimal]) -> list[str]:
    """The amounts in an answer that weren't given, as it wrote them, each once."""
    found: dict[Decimal, str] = {}
    for written, amount in _read(_DOLLARS, answer):
        if amount not in given:
            found.setdefault(amount, written)
    return list(found.values())


def _read(pattern: re.Pattern[str], text: str) -> Iterator[tuple[str, Decimal]]:
    for match in pattern.finditer(text):
        yield match[0], Decimal(match[1].replace(",", "")) * (1000 if match[2] else 1)
