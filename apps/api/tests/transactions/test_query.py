import datetime as dt
import uuid

import pytest

from moneythread.platform.weeks import week_span
from moneythread.transactions.models import Direction, TransactionQuery, TransactionSort
from moneythread.transactions.query import read_query


def test_when_the_address_has_no_filters_then_the_query_is_the_pages_default():
    assert read_query({}) == TransactionQuery()


def test_when_the_address_has_filters_then_each_is_read_as_the_page_reads_it():
    checking, savings, taxis = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    query = read_query({
        "month": ["2026-12"],
        "account": [str(checking), str(savings)],
        "category": [str(taxis)],
        "q": ["uber"],
        "direction": ["out"],
        "transfers": ["hide"],
        "sort": ["amount"],
        "dir": ["asc"],
        "week": ["2026-12-07"],
    })

    assert query == TransactionQuery(
        sort=TransactionSort.AMOUNT,
        descending=False,
        search="uber",
        account_ids=(checking, savings),
        category_ids=(taxis,),
        direction=Direction.OUT,
        months=(dt.date(2026, 12, 1),),
        week=week_span(dt.date(2026, 12, 7)),
        hide_own_transfers=True,
    )


def test_when_a_one_value_filter_comes_twice_then_the_last_one_counts():
    assert read_query({"q": ["uber", "lyft"]}).search == "lyft"


def test_when_the_address_has_a_parameter_the_page_doesnt_know_then_it_is_left_out():
    assert read_query({"utm_source": ["mail"]}) == TransactionQuery()


@pytest.mark.parametrize(
    "params",
    [
        {"month": ["December"]},
        {"account": ["not-an-id"]},
        {"page_size": ["0"]},
        {"week": ["2026-11-30"], "month": ["2026-12"]},
        {"cursor": ["not-a-cursor"]},
    ],
)
def test_when_a_filter_is_not_what_the_page_sends_then_it_is_refused(params):
    with pytest.raises(ValueError):
        read_query(params)
