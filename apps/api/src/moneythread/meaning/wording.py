"""What the models are sent and how their answers are read. Pure: no model, no database."""

import json

from moneythread.meaning.models import RowText

JUDGE_INSTRUCTIONS = (
    "You pick which of the user's bank transactions match their search. Bank names are often abbreviated "
    "(AMZN is Amazon, SQ * is a Square shop). Reply with only a JSON array of the matching numbers, e.g. [2, 5]. "
    "Reply [] when none match. Don't include near misses."
)


def document(row: RowText) -> str:
    """A row as embeddinggemma stores it: the labels it was trained with, the bank name as the title."""
    return f"title: {row.title} | text: {row.details.replace('; ', ', ') or 'none'}"


def query(search: str) -> str:
    """A search as embeddinggemma reads one, so it lands near the rows it means."""
    return f"task: search result | query: {search}"


def judge_messages(search: str, texts: list[str]) -> list[dict]:
    listing = "\n".join(f"{number}. {text}" for number, text in enumerate(texts, start=1))
    return [
        {"role": "system", "content": JUDGE_INSTRUCTIONS},
        {"role": "user", "content": f"Search: {search}\n\nTransactions:\n{listing}"},
    ]


def picked(reply: str | None, *, count: int) -> list[int] | None:
    """The positions (from 0) of the rows the judge named, in its order; None when it wrote no readable list."""
    if not reply:
        return None
    start, end = reply.find("["), reply.rfind("]")
    if start < 0 or end < start:
        return None
    try:
        numbers = json.loads(reply[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(numbers, list):
        return None
    positions: list[int] = []
    for number in numbers:
        if isinstance(number, int) and not isinstance(number, bool) and 1 <= number <= count and number - 1 not in positions:
            positions.append(number - 1)
    return positions
