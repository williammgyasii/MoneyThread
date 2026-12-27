import datetime as dt
import uuid

import pytest

from moneythread.coin.models import ToolUse
from moneythread.coin.page import Page, page_words, read_page, taken_from_page
from moneythread.transactions.models import Direction, TransactionQuery

TODAY = dt.date(2026, 12, 12)
DECEMBER, NOVEMBER = dt.date(2026, 12, 1), dt.date(2026, 11, 1)
EATING_OUT = uuid.uuid4()


def test_when_he_is_on_transactions_then_its_filters_are_read_as_the_page_reads_them():
    page = read_page("/transactions", {"month": ["2026-12"], "q": ["uber"], "direction": ["out"]}, TODAY)

    assert page == Page(
        "/transactions",
        "Transactions",
        months=(DECEMBER,),
        transactions=TransactionQuery(search="uber", direction=Direction.OUT, months=(DECEMBER,)),
    )


def test_when_transactions_has_no_month_then_no_month_is_on_the_page():
    page = read_page("/transactions", {}, TODAY)

    assert page is not None and page.months == ()


@pytest.mark.parametrize("path", ["/categories", "/budget"])
def test_when_categories_or_budget_name_no_month_then_the_page_shows_this_month(path):
    page = read_page(path, {}, TODAY)

    assert page is not None and page.months == (DECEMBER,)


def test_when_categories_has_months_tagged_and_a_category_open_then_both_are_read():
    page = read_page("/categories", {"month": ["2026-11", "2026-12"], "open": [str(EATING_OUT)]}, TODAY)

    assert page == Page("/categories", "Categories", months=(NOVEMBER, DECEMBER), category_id=EATING_OUT)


def test_when_categories_shows_every_month_then_no_month_is_on_the_page():
    page = read_page("/categories", {"month": ["all"]}, TODAY)

    assert page is not None and page.months == ()


def test_when_budget_names_a_month_then_that_month_is_on_the_page():
    page = read_page("/budget", {"month": ["2026-11"]}, TODAY)

    assert page is not None and page.months == (NOVEMBER,)


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/settings", {}),
        ("/transactions", {"month": ["December"]}),
        ("/categories", {"open": ["not-an-id"]}),
    ],
)
def test_when_the_address_cant_be_read_then_there_is_no_page(path, params):
    assert read_page(path, params, TODAY) is None


def test_a_page_with_nothing_on_it_is_just_its_name():
    assert read_page("/recurring", {}, TODAY) == Page("/recurring", "Recurring")


def test_the_page_is_named_in_plain_words_with_what_it_shows():
    page = Page(
        "/transactions",
        "Transactions",
        months=(DECEMBER,),
        transactions=TransactionQuery(search="uber", category_ids=(EATING_OUT,), months=(DECEMBER,)),
    )

    assert page_words(page, {EATING_OUT: "Eating out"}) == 'Transactions, December 2026, the Eating out category, searching "uber"'


def test_an_open_category_is_named():
    page = Page("/categories", "Categories", months=(NOVEMBER, DECEMBER), category_id=EATING_OUT)

    assert page_words(page, {EATING_OUT: "Eating out"}) == "Categories, November 2026 and December 2026, Eating out open"


def test_when_the_question_left_the_month_out_and_a_tool_read_the_pages_month_then_the_answer_took_it_from_the_page():
    page = Page("/transactions", "Transactions", months=(DECEMBER,))

    taken = taken_from_page(page, "How much did I spend on Eating out?", [ToolUse("Categories", DECEMBER)])

    assert taken == ["December 2026"]


@pytest.mark.parametrize("question", ["How much on Eating out in November?", "Eating out in Dec?", "Eating out this month?", "Eating out in 2026-12?"])
def test_when_the_question_names_a_month_then_nothing_was_taken_from_the_page(question):
    page = Page("/transactions", "Transactions", months=(DECEMBER,))

    assert taken_from_page(page, question, [ToolUse("Categories", DECEMBER)]) == []


def test_when_the_tool_read_another_month_than_the_pages_then_nothing_was_taken_from_the_page():
    page = Page("/transactions", "Transactions", months=(DECEMBER,))

    assert taken_from_page(page, "How much on Eating out?", [ToolUse("Categories", NOVEMBER)]) == []
