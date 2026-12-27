from datetime import date
from decimal import Decimal
from uuid import uuid4

from moneythread.planning.models import Recurring, RecurringStreamView
from moneythread.planning.routes import recurring_json


def test_a_stream_says_the_name_to_show_beside_what_the_bank_sent():
    payroll = RecurringStreamView(
        id=uuid4(), account_name="Plaid Checking", direction="inflow", description="PAYROLL ACME", merchant_name=None,
        shown_name="PAYROLL ACME", frequency="BIWEEKLY", average_amount=Decimal("2500.00"), monthly_amount=Decimal("5416.67"),
        iso_currency_code="USD", last_date=date(2026, 12, 4), predicted_next_date=date(2026, 12, 18), category=None,
        category_detailed=None,
    )

    [json] = recurring_json(Recurring(streams=[payroll], hidden=[], monthly_in=Decimal("5416.67"), monthly_out=Decimal("0")))["streams"]

    assert (json["shown_name"], json["description"], json["merchant_name"]) == ("PAYROLL ACME", "PAYROLL ACME", None)
