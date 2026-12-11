import csv
from collections import Counter
from pathlib import Path

import pytest

from moneythread.categories.starter import FALLBACK_CODE, STARTER
from moneythread.transactions.models import OWN_TRANSFERS

# Plaid's taxonomy as published on 2026-12-05 (plaid.com/documents/pfc-taxonomy-all.csv).
TAXONOMY = [
    row
    for row in csv.reader((Path(__file__).parent / "pfc-taxonomy-all.csv").open())
    if len(row) >= 6 and row[0].isupper() and "_" in row[1]
]
# Each detailed code with its top-level code, in either version.
DETAILED = {row[1]: row[0] for row in TAXONOMY} | {row[4]: row[3] for row in TAXONOMY if "/" not in row[4]}
PRIMARIES = set(DETAILED.values())


def claims() -> dict[str, str]:
    return {code: category.name for category in STARTER for code in category.plaid_codes}


def filed_in(code: str) -> str:
    """Where a row with this detailed code lands: its own code first, then its top-level one, as filing does."""
    claimed = claims()
    return claimed.get(code) or claimed[DETAILED[code]]


def test_the_list_is_short_and_in_three_types():
    by_type = Counter(category.type for category in STARTER)

    assert len(STARTER) == 20
    assert by_type == {"income": 2, "expense": 16, "transfer": 2}
    assert len({category.name for category in STARTER}) == len(STARTER)


def test_no_code_is_claimed_twice_and_every_top_level_code_has_a_home():
    claimed = Counter(code for category in STARTER for code in category.plaid_codes)

    assert {code for code, times in claimed.items() if times > 1} == set()
    assert PRIMARIES - claimed.keys() == set()
    assert claimed.keys() - PRIMARIES - DETAILED.keys() == set()


def test_the_fallback_code_has_a_category():
    assert claims()[FALLBACK_CODE] == "Other"


@pytest.mark.parametrize(
    ("code", "category"),
    [
        ("INCOME_WAGES", "Paycheck"),
        ("INCOME_SALARY", "Paycheck"),
        ("INCOME_DIVIDENDS", "Other income"),
        ("TRANSFER_IN_DEPOSIT", "Other income"),
        ("LOAN_DISBURSEMENTS_PERSONAL", "Other income"),
        ("RENT_AND_UTILITIES_RENT", "Rent"),
        ("RENT_AND_UTILITIES_GAS_AND_ELECTRICITY", "Utilities"),
        ("RENT_AND_UTILITIES_WATER", "Utilities"),
        ("RENT_AND_UTILITIES_SEWAGE_AND_WASTE_MANAGEMENT", "Utilities"),
        ("RENT_AND_UTILITIES_OTHER_UTILITIES", "Utilities"),
        ("HOME_IMPROVEMENT_FURNITURE", "Utilities"),
        ("RENT_AND_UTILITIES_TELEPHONE", "Bills and subscriptions"),
        ("RENT_AND_UTILITIES_INTERNET_AND_CABLE", "Bills and subscriptions"),
        ("GENERAL_SERVICES_OTHER_GENERAL_SERVICES", "Bills and subscriptions"),
        ("GENERAL_SERVICES_INSURANCE", "Bills and subscriptions"),
        ("GOVERNMENT_AND_NON_PROFIT_TAX_PAYMENT", "Bills and subscriptions"),
        ("FOOD_AND_DRINK_GROCERIES", "Groceries"),
        ("FOOD_AND_DRINK_COFFEE", "Eating out"),
        ("FOOD_AND_DRINK_RESTAURANT", "Eating out"),
        ("TRANSPORTATION_TAXIS_AND_RIDE_SHARES", "Transport"),
        ("GENERAL_SERVICES_AUTOMOTIVE", "Transport"),
        ("GENERAL_MERCHANDISE_ONLINE_MARKETPLACES", "Shopping"),
        ("MEDICAL_PHARMACIES_AND_SUPPLEMENTS", "Health"),
        ("PERSONAL_CARE_GYMS_AND_FITNESS_CENTERS", "Health"),
        ("ENTERTAINMENT_TV_AND_MOVIES", "Entertainment"),
        ("TRAVEL_FLIGHTS", "Travel"),
        ("TRANSFER_OUT_WIRE", "Family and gifts"),
        ("TRANSFER_OUT_TRANSFER_OUT_FROM_APPS", "Family and gifts"),
        ("GOVERNMENT_AND_NON_PROFIT_DONATIONS", "Church"),
        ("GENERAL_SERVICES_CHILDCARE", "Family and gifts"),
        ("GENERAL_MERCHANDISE_GIFTS_AND_NOVELTIES", "Family and gifts"),
        ("BANK_FEES_ATM_FEES", "Fees"),
        ("LOAN_PAYMENTS_CAR_PAYMENT", "Debt payments"),
        ("LOAN_PAYMENTS_STUDENT_LOAN_PAYMENT", "Debt payments"),
        ("TRANSFER_OUT_WITHDRAWAL", "Other"),
        ("OTHER_OTHER", "Other"),
        ("TRANSFER_IN_ACCOUNT_TRANSFER", "Between my accounts"),
        ("TRANSFER_OUT_SAVINGS", "Between my accounts"),
        ("TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS", "Between my accounts"),
        ("LOAN_PAYMENTS_CREDIT_CARD_PAYMENT", "Credit card payments"),
    ],
)
def test_each_plaid_code_lands_in_its_short_list_category(code, category):
    assert filed_in(code) == category


def test_every_plaid_code_in_either_version_lands_somewhere():
    assert {code for code in DETAILED if filed_in(code) is None} == set()


def test_moves_between_the_readers_own_accounts_are_transfers():
    types = {category.name: category.type for category in STARTER}

    assert {code: types[filed_in(code)] for code in OWN_TRANSFERS} == {code: "transfer" for code in OWN_TRANSFERS}


def test_tithe_takes_no_plaid_code_its_rows_come_from_his_rules():
    assert next(category for category in STARTER if category.name == "Tithe").plaid_codes == ()
