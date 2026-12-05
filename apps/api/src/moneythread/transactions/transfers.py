from collections.abc import Iterable
from uuid import UUID

from moneythread.transactions.models import OWN_TRANSFERS, TransferCandidate, TransferSide

# How far apart the two sides of one move can post: banks settle a transfer out and its arrival on different days.
TRANSFER_WINDOW_DAYS = 3


def is_own_transfer(category_detailed: str | None) -> bool:
    return category_detailed in OWN_TRANSFERS


def pair_own_transfers(candidates: Iterable[TransferCandidate]) -> dict[UUID, TransferSide]:
    """Each row's other side, one to one: the nearest dates pair first, and a row already paired is taken.

    A row that moves the same amount every week has a candidate in the next week too; pairing the nearest first
    keeps each week with its own, and no other side is given to two rows.
    """
    pairs: dict[UUID, TransferSide] = {}
    nearest_first = sorted(candidates, key=lambda c: (c.gap, c.out.date, c.out.id, c.into.id))
    for candidate in nearest_first:
        if candidate.out.id in pairs or candidate.into.id in pairs:
            continue
        pairs[candidate.out.id] = candidate.into
        pairs[candidate.into.id] = candidate.out
    return pairs
