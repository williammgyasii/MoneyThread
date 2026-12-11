"""The categories a reader starts with: a short list in plain words, under income, expense or transfer, with every
Plaid code (personal finance categories, v1 and v2) filed into one of them. A category claims Plaid's top-level codes
whole and the detailed codes that belong elsewhere, so a code Plaid adds later still lands somewhere.
Source: plaid.com/documents/pfc-taxonomy-all.csv (2026-12-05).

Plaid's transfer codes are split by meaning: moves between the reader's own accounts are transfers, money sent to or
received from other people is an expense or income.
"""

from moneythread.categories.models import StarterCategory

# Where a row with no Plaid category, or a code no category claims, is filed.
FALLBACK_CODE = "OTHER"

STARTER: tuple[StarterCategory, ...] = (
    StarterCategory("income", "Paycheck", "#1f8f63", "banknote", ("INCOME_SALARY", "INCOME_WAGES", "INCOME_MILITARY")),
    StarterCategory("income", "Other income", "#0e9f8e", "arrow-down-left", ("INCOME", "TRANSFER_IN", "LOAN_DISBURSEMENTS")),
    StarterCategory("expense", "Rent", "#ca8a04", "house", ("RENT_AND_UTILITIES_RENT",)),
    StarterCategory("expense", "Utilities", "#f59e0b", "zap", ("RENT_AND_UTILITIES", "HOME_IMPROVEMENT")),
    StarterCategory("expense", "Groceries", "#65a30d", "shopping-cart", ("FOOD_AND_DRINK_GROCERIES",)),
    StarterCategory("expense", "Eating out", "#ea7a1a", "utensils", ("FOOD_AND_DRINK",)),
    StarterCategory("expense", "Transport", "#7c6cf0", "car", ("TRANSPORTATION", "GENERAL_SERVICES_AUTOMOTIVE")),
    StarterCategory("expense", "Shopping", "#3b6cf6", "shopping-bag", ("GENERAL_MERCHANDISE",)),
    StarterCategory(
        "expense",
        "Bills and subscriptions",
        "#0891b2",
        "receipt",
        ("GENERAL_SERVICES", "GOVERNMENT_AND_NON_PROFIT", "RENT_AND_UTILITIES_TELEPHONE", "RENT_AND_UTILITIES_INTERNET_AND_CABLE"),
    ),
    StarterCategory("expense", "Health", "#e11d48", "stethoscope", ("MEDICAL", "PERSONAL_CARE")),
    StarterCategory("expense", "Entertainment", "#d946ef", "clapperboard", ("ENTERTAINMENT",)),
    StarterCategory("expense", "Travel", "#0284c7", "plane", ("TRAVEL",)),
    StarterCategory(
        "expense",
        "Family and gifts",
        "#db2777",
        "gift",
        (
            "TRANSFER_OUT_WIRE",
            "TRANSFER_OUT_TRANSFER_OUT_FROM_APPS",
            "GENERAL_SERVICES_CHILDCARE",
            "GENERAL_MERCHANDISE_GIFTS_AND_NOVELTIES",
        ),
    ),
    StarterCategory("expense", "Church", "#7c3aed", "church", ("GOVERNMENT_AND_NON_PROFIT_DONATIONS",)),
    # Plaid can't tell a tithe from other giving; his rules file it.
    StarterCategory("expense", "Tithe", "#a855f7", "hand-coins", ()),
    StarterCategory("expense", "Fees", "#c8443a", "badge-dollar-sign", ("BANK_FEES",)),
    StarterCategory("expense", "Debt payments", "#4f46e5", "landmark", ("LOAN_PAYMENTS",)),
    StarterCategory("expense", "Other", "#a8a29e", "circle", ("OTHER", "TRANSFER_OUT")),
    StarterCategory(
        "transfer",
        "Between my accounts",
        "#0e7490",
        "arrow-left-right",
        (
            "TRANSFER_IN_ACCOUNT_TRANSFER",
            "TRANSFER_OUT_ACCOUNT_TRANSFER",
            "TRANSFER_IN_SAVINGS",
            "TRANSFER_OUT_SAVINGS",
            "TRANSFER_IN_INVESTMENT_AND_RETIREMENT_FUNDS",
            "TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS",
            "TRANSFER_OUT_CRYPTO",
        ),
    ),
    StarterCategory("transfer", "Credit card payments", "#475569", "credit-card", ("LOAN_PAYMENTS_CREDIT_CARD_PAYMENT",)),
)
