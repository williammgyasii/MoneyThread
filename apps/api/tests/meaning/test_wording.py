from uuid import uuid4

from moneythread.meaning import wording
from moneythread.meaning.models import RowText


def a_row(title: str, details: str) -> RowText:
    return RowText(id=uuid4(), user_id=uuid4(), title=title, details=details, text_md5="x")


def test_when_a_row_is_written_for_the_embedding_model_then_it_carries_the_document_labels():
    assert wording.document(a_row("UBER *TRIP", "Uber; Transport; note: airport")) == (
        "title: UBER *TRIP | text: Uber, Transport, note: airport"
    )


def test_when_a_row_has_no_words_besides_its_name_then_its_text_says_none():
    assert wording.document(a_row("ATM WITHDRAWAL", "")) == "title: ATM WITHDRAWAL | text: none"


def test_when_a_search_is_written_for_the_embedding_model_then_it_carries_the_query_label():
    assert wording.query("rides") == "task: search result | query: rides"


def test_when_the_judge_is_asked_then_it_gets_the_search_and_the_rows_numbered_from_1():
    messages = wording.judge_messages("rides", ["UBER *TRIP; Uber", "LYFT RIDE"])

    assert [m["role"] for m in messages] == ["system", "user"]
    assert "JSON array" in messages[0]["content"]
    assert messages[1]["content"] == "Search: rides\n\nTransactions:\n1. UBER *TRIP; Uber\n2. LYFT RIDE"


def test_when_the_judge_lists_numbers_then_they_become_positions_in_its_order():
    assert wording.picked("[3, 1]", count=3) == [2, 0]


def test_when_the_judge_writes_around_its_list_then_only_the_list_is_read():
    assert wording.picked("The matches are [2].", count=3) == [1]


def test_when_the_judge_names_a_number_out_of_range_or_twice_then_it_is_dropped():
    assert wording.picked("[0, 2, 2, 9, \"4\"]", count=3) == [1]


def test_when_the_judge_picks_none_then_there_are_no_positions():
    assert wording.picked("[]", count=3) == []


def test_when_the_judge_writes_no_readable_list_then_the_answer_is_none():
    assert wording.picked("I think the Uber one", count=3) is None
    assert wording.picked("[1, 2", count=3) is None
    assert wording.picked(None, count=3) is None
