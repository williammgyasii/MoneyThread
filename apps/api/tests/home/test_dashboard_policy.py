import datetime as dt
from decimal import Decimal
from uuid import uuid4

from moneythread.accounts.models import AccountView
from moneythread.home.dashboard import summarize

EARLY = dt.datetime(2026, 12, 3, 6, 0, tzinfo=dt.UTC)
LATE = dt.datetime(2026, 12, 3, 7, 0, tzinfo=dt.UTC)


def account(type: str, balance: str | None, *, as_of: dt.datetime | None = LATE) -> AccountView:
    return AccountView(
        id=uuid4(),
        bank_link_id=uuid4(),
        institution_name="First Platypus Bank",
        name=f"Plaid {type}",
        mask=None,
        type=type,
        subtype=None,
        current_balance=None if balance is None else Decimal(balance),
        available_balance=None,
        iso_currency_code="USD",
        balance_as_of=as_of,
    )


def test_when_accounts_are_summed_then_each_type_goes_in_its_bucket_and_net_worth_is_what_you_have_minus_what_you_owe():
    summary = summarize(
        [
            account("depository", "110.00"),
            account("depository", "12060.00"),
            account("investment", "23631.98"),
            account("credit", "-410.00"),
            account("credit", "-5020.00"),
            account("loan", "-23211.33"),
        ]
    )

    assert summary.cash == Decimal("12170.00")
    assert summary.investments == Decimal("23631.98")
    assert summary.credit_owed == Decimal("-5430.00")
    assert summary.loans_owed == Decimal("-23211.33")
    assert summary.net_worth == Decimal("7160.65")


def test_when_an_account_is_of_another_type_then_it_counts_in_net_worth_only():
    summary = summarize([account("depository", "100.00"), account("other", "50.00")])

    assert (summary.cash, summary.net_worth) == (Decimal("100.00"), Decimal("150.00"))
    assert (summary.investments, summary.credit_owed, summary.loans_owed) == (Decimal("0.00"),) * 3


def test_when_a_bank_gives_no_balance_for_an_account_then_it_is_left_out():
    summary = summarize([account("depository", "100.00"), account("depository", None)])

    assert (summary.cash, summary.net_worth) == (Decimal("100.00"), Decimal("100.00"))


def test_when_there_are_no_accounts_then_everything_is_zero_and_there_is_no_time():
    summary = summarize([])

    assert summary.net_worth == Decimal("0.00")
    assert summary.as_of is None


def test_when_balances_were_fetched_at_different_times_then_the_summary_is_as_of_the_oldest():
    summary = summarize([account("depository", "1.00", as_of=LATE), account("credit", "-1.00", as_of=EARLY)])

    assert summary.as_of == EARLY


def test_when_an_account_has_only_a_cached_balance_then_the_time_comes_from_the_others():
    summary = summarize([account("depository", "1.00", as_of=None), account("credit", "-1.00", as_of=EARLY)])

    assert summary.as_of == EARLY
