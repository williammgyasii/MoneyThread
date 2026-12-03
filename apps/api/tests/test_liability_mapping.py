from datetime import date
from decimal import Decimal

from moneythread.services.liabilities import to_liability_records


def credit_card(**overrides):
    return {
        "account_id": "card-1",
        "aprs": [
            {"apr_percentage": 29.99, "apr_type": "purchase_apr", "balance_subject_to_apr": 640.5},
            {"apr_percentage": 31.24, "apr_type": "cash_apr", "balance_subject_to_apr": 0},
        ],
        "is_overdue": False,
        "last_payment_amount": 120,
        "last_payment_date": "2026-11-14",
        "last_statement_balance": 640.5,
        "last_statement_issue_date": "2026-11-20",
        "minimum_payment_amount": 35,
        "next_payment_due_date": "2026-12-04",
        **overrides,
    }


def student_loan(**overrides):
    return {
        "account_id": "loan-1",
        "interest_rate_percentage": 5.25,
        "is_overdue": True,
        "last_payment_amount": 210.1,
        "last_payment_date": "2026-11-01",
        "last_statement_balance": 18_400,
        "minimum_payment_amount": 210.1,
        "next_payment_due_date": "2026-12-01",
        "loan_name": "Direct Unsubsidized",
        "expected_payoff_date": "2034-06-01",
        **overrides,
    }


def mortgage(**overrides):
    return {
        "account_id": "home-1",
        "interest_rate": {"percentage": 6.1, "type": "fixed"},
        "last_payment_amount": 2_150,
        "last_payment_date": "2026-11-01",
        "next_monthly_payment": 2_150,
        "next_payment_due_date": "2026-12-01",
        "past_due_amount": 0,
        "maturity_date": "2054-11-01",
        **overrides,
    }


def only(records):
    assert len(records) == 1
    return records[0]


def test_when_a_credit_card_is_mapped_then_its_bill_comes_from_plaid():
    record = only(to_liability_records({"credit": [credit_card()], "student": None, "mortgage": None}))

    assert (record.plaid_account_id, record.kind) == ("card-1", "credit")
    assert record.minimum_payment == Decimal("35.00")
    assert record.next_payment_due_date == date(2026, 12, 4)
    assert record.last_statement_balance == Decimal("640.50")
    assert (record.last_payment_amount, record.last_payment_date) == (Decimal("120.00"), date(2026, 11, 14))
    assert record.is_overdue is False


def test_when_a_credit_card_has_several_aprs_then_the_purchase_apr_is_its_rate():
    record = only(to_liability_records({"credit": [credit_card()]}))

    assert record.interest_rate_percent == Decimal("29.99")


def test_when_a_credit_card_has_no_purchase_apr_then_it_has_no_rate():
    record = only(to_liability_records({"credit": [credit_card(aprs=[{"apr_percentage": 31.24, "apr_type": "cash_apr"}])]}))

    assert record.interest_rate_percent is None


def test_when_a_credit_card_is_mapped_then_every_apr_is_kept_in_the_details():
    record = only(to_liability_records({"credit": [credit_card()]}))

    assert [apr["apr_type"] for apr in record.details["aprs"]] == ["purchase_apr", "cash_apr"]
    assert record.details["last_statement_issue_date"] == "2026-11-20"


def test_when_a_student_loan_is_mapped_then_its_rate_and_extras_come_from_plaid():
    record = only(to_liability_records({"student": [student_loan()]}))

    assert (record.plaid_account_id, record.kind) == ("loan-1", "student")
    assert record.interest_rate_percent == Decimal("5.25")
    assert record.minimum_payment == Decimal("210.10")
    assert record.is_overdue is True
    assert record.details["expected_payoff_date"] == "2034-06-01"


def test_when_a_mortgage_is_mapped_then_its_monthly_payment_is_the_minimum():
    record = only(to_liability_records({"mortgage": [mortgage()]}))

    assert (record.plaid_account_id, record.kind) == ("home-1", "mortgage")
    assert record.minimum_payment == Decimal("2150.00")
    assert record.interest_rate_percent == Decimal("6.10")
    assert record.last_statement_balance is None
    assert record.details["maturity_date"] == "2054-11-01"


def test_when_a_mortgage_has_money_past_due_then_it_is_overdue():
    record = only(to_liability_records({"mortgage": [mortgage(past_due_amount=310)]}))

    assert record.is_overdue is True


def test_when_a_mapped_field_is_in_its_own_column_then_the_details_dont_repeat_it():
    record = only(to_liability_records({"credit": [credit_card()]}))

    assert {"account_id", "minimum_payment_amount", "next_payment_due_date", "is_overdue"}.isdisjoint(record.details)


def test_when_plaid_leaves_a_field_empty_then_it_stays_empty():
    card = credit_card(minimum_payment_amount=None, next_payment_due_date=None, last_payment_date=None, is_overdue=None)

    record = only(to_liability_records({"credit": [card]}))

    assert (record.minimum_payment, record.next_payment_due_date, record.last_payment_date) == (None, None, None)
    assert record.is_overdue is None


def test_when_a_bank_has_every_kind_then_each_becomes_a_record():
    records = to_liability_records({"credit": [credit_card()], "student": [student_loan()], "mortgage": [mortgage()]})

    assert [record.kind for record in records] == ["credit", "student", "mortgage"]


def test_when_a_bank_has_no_liabilities_then_there_are_no_records():
    assert to_liability_records({"credit": None, "student": None, "mortgage": None}) == []
