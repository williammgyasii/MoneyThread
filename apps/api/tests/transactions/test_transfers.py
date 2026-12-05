import datetime as dt
from uuid import UUID, uuid4

from moneythread.transactions.models import TransferCandidate, TransferSide
from moneythread.transactions.transfers import pair_own_transfers

CHECKING, SAVINGS, CARD = uuid4(), uuid4(), uuid4()


def side(account_id: UUID, day: int) -> TransferSide:
    return TransferSide(id=uuid4(), account_id=account_id, account_name="x", account_mask=None, date=dt.date(2026, 11, day))


def candidate(out: TransferSide, into: TransferSide) -> TransferCandidate:
    return TransferCandidate(out=out, into=into)


def test_when_one_transfer_out_meets_one_in_then_each_names_the_other():
    out, into = side(CHECKING, 5), side(SAVINGS, 6)

    pairs = pair_own_transfers([candidate(out, into)])

    assert pairs == {out.id: into, into.id: out}


def test_when_two_transfers_out_want_one_in_then_the_nearer_date_has_it_and_the_other_has_none():
    near, far, into = side(CHECKING, 5), side(CARD, 3), side(SAVINGS, 5)

    pairs = pair_own_transfers([candidate(far, into), candidate(near, into)])

    assert pairs == {near.id: into, into.id: near}


def test_when_the_same_amount_moves_every_few_days_then_each_move_pairs_with_its_own():
    moves = [(side(CHECKING, day), side(SAVINGS, day + 1)) for day in (1, 4, 7)]
    # Three days apart, so each move's in is also a candidate for its neighbours' outs.
    candidates = [candidate(out, into) for out, _ in moves for _, into in moves if abs((into.date - out.date).days) <= 3]
    assert len(candidates) > len(moves)

    pairs = pair_own_transfers(candidates)

    assert all(pairs[out.id] == into and pairs[into.id] == out for out, into in moves)


def test_when_two_transfers_out_are_as_near_then_the_earlier_one_has_it():
    earlier, later, into = side(CHECKING, 1), side(CARD, 3), side(SAVINGS, 2)

    pairs = pair_own_transfers([candidate(later, into), candidate(earlier, into)])

    assert pairs[into.id] == earlier and later.id not in pairs


def test_when_there_are_no_candidates_then_nothing_pairs():
    assert pair_own_transfers([]) == {}
