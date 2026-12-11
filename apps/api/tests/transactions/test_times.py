import datetime as dt

from moneythread.transactions.times import bank_time

PAID = dt.datetime(2026, 12, 5, 14, 12, tzinfo=dt.UTC)
POSTED = dt.datetime(2026, 12, 6, 9, 30, tzinfo=dt.UTC)
MIDNIGHT = dt.datetime(2026, 12, 5, 0, 0, tzinfo=dt.UTC)


def test_when_the_bank_gave_the_moment_it_was_paid_then_that_is_the_time():
    assert bank_time(authorized_datetime=PAID, datetime=POSTED) == PAID


def test_when_the_bank_gave_only_when_it_posted_then_that_is_the_time():
    assert bank_time(authorized_datetime=None, datetime=POSTED) == POSTED


def test_when_the_bank_gave_no_time_then_there_is_none():
    assert bank_time(authorized_datetime=None, datetime=None) is None


def test_when_the_paid_time_is_a_default_midnight_then_the_posted_time_is_used():
    assert bank_time(authorized_datetime=MIDNIGHT, datetime=POSTED) == POSTED


def test_when_every_time_is_a_default_midnight_then_there_is_none():
    assert bank_time(authorized_datetime=MIDNIGHT, datetime=MIDNIGHT) is None


def test_when_a_time_is_one_second_past_midnight_then_it_is_real():
    one_past = MIDNIGHT.replace(second=1)
    assert bank_time(authorized_datetime=one_past, datetime=None) == one_past
