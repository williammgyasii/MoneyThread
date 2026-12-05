# Plaid categories for money that stays yours, only moved: counting it would count it twice
# (the card's spending, then paying the card). Payment apps, wires and withdrawals leave you.
OWN_TRANSFERS = frozenset(
    {
        "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT",
        "TRANSFER_IN_ACCOUNT_TRANSFER",
        "TRANSFER_OUT_ACCOUNT_TRANSFER",
        "TRANSFER_IN_SAVINGS",
        "TRANSFER_OUT_SAVINGS",
        "TRANSFER_IN_INVESTMENT_AND_RETIREMENT_FUNDS",
        "TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS",
    }
)


def is_own_transfer(category_detailed: str | None) -> bool:
    return category_detailed in OWN_TRANSFERS
