from decimal import Decimal

import pytest

from moneythread.coin.amounts import in_text, typed, unmatched


def money(*amounts: str) -> set[Decimal]:
    return {Decimal(amount) for amount in amounts}


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("You spent $1,234.56.", money("1234.56")),
        ("It was $12, then $9.5.", money("12", "9.5")),
        ("**$640.00** on Family, -$37.36 left", money("640.00", "37.36")),
        ("It came to $\u202f1,000.00", money("1000.00")),
        ("About $1.8k or $2 K", money("1800", "2000")),
        ("$1234567.89 and $1,234,567.89", money("1234567.89")),
        ("9 rows in 2026, 40% of it", set()),
        ("", set()),
    ],
)
def test_the_dollar_amounts_in_a_text_are_read_however_they_are_written(text, amounts):
    assert in_text(text) == amounts


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("Can I afford a $900 flight?", money("900")),
        ("Can I afford a 900 dollar flight?", money("900")),
        ("a car for 5k", money("5000")),
        ("a car for $12,500", money("12500")),
        ("Should I buy a car?", set()),
    ],
)
def test_his_own_numbers_count_with_or_without_the_dollar_sign(text, amounts):
    assert typed(text) == amounts


def test_when_every_amount_was_given_then_nothing_is_unmatched():
    assert unmatched("**$640.00** on Family and $12 on Uber.", money("640.00", "12.00", "9.99")) == []


def test_when_coin_added_two_amounts_up_then_the_sum_is_named_as_it_was_written():
    assert unmatched("$640.00 and $400.00, so $1,040.00 on those two.", money("640.00", "400.00")) == ["$1,040.00"]


def test_when_an_amount_was_rounded_then_it_is_unmatched():
    assert unmatched("About $1.8k went out.", money("1803.20")) == ["$1.8k"]


def test_when_a_made_up_amount_is_said_twice_then_it_is_named_once_in_the_order_written():
    assert unmatched("$50.00, then $20.00, then $50 again.", set()) == ["$50.00", "$20.00"]
