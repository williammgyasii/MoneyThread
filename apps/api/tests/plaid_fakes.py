import datetime as dt
from typing import Any

from moneythread.banks.models import InstitutionBranding
from moneythread.banks.plaid_client import ExchangedToken, Liabilities, PlaidError, RecurringStreams, SyncPage

NO_LIABILITIES = Liabilities(accounts=[], liabilities={"credit": None, "student": None, "mortgage": None})


def plaid_transaction(transaction_id: str, **overrides) -> dict[str, Any]:
    """A transaction as Plaid's /transactions/sync sends it (money out is positive)."""
    return {
        "transaction_id": transaction_id,
        "account_id": "a1",
        "amount": 5.4,
        "date": "2026-11-30",
        "authorized_date": None,
        "name": "Uber 063015 SF**POOL**",
        "merchant_name": "Uber",
        "iso_currency_code": "USD",
        "pending": False,
        "personal_finance_category": {
            "primary": "TRANSPORTATION",
            "detailed": "TRANSPORTATION_TAXIS_AND_RIDE_SHARES",
        },
        **overrides,
    }


def plaid_account(
    account_id: str,
    *,
    type: str = "depository",
    subtype: str = "checking",
    current: float | None = 110,
    available: float | None = 100,
) -> dict[str, Any]:
    return {
        "account_id": account_id,
        "name": "Plaid Checking",
        "official_name": "Plaid Gold Standard 0% Interest Checking",
        "mask": "0000",
        "type": type,
        "subtype": subtype,
        "balances": {"current": current, "available": available, "iso_currency_code": "USD"},
    }


def plaid_stream(stream_id: str, *, account_id: str = "a1", amount: float = 15.49, **overrides) -> dict[str, Any]:
    """A stream as Plaid's /transactions/recurring/get sends it (money out is positive)."""
    return {
        "stream_id": stream_id,
        "account_id": account_id,
        "description": "NETFLIX.COM",
        "merchant_name": "Netflix",
        "first_date": "2026-01-15",
        "last_date": "2026-11-15",
        "predicted_next_date": "2026-12-15",
        "frequency": "MONTHLY",
        "transaction_ids": [],
        "average_amount": {"amount": amount, "iso_currency_code": "USD"},
        "last_amount": {"amount": amount, "iso_currency_code": "USD"},
        "is_active": True,
        "status": "MATURE",
        "personal_finance_category": {"primary": "ENTERTAINMENT", "detailed": "ENTERTAINMENT_TV_AND_MOVIES"},
        **overrides,
    }


def plaid_credit_card(account_id: str, **overrides) -> dict[str, Any]:
    """A credit card's bill as Plaid's /liabilities/get sends it."""
    return {
        "account_id": account_id,
        "aprs": [{"apr_percentage": 29.99, "apr_type": "purchase_apr", "balance_subject_to_apr": 640.5}],
        "is_overdue": False,
        "last_payment_amount": 120,
        "last_payment_date": "2026-11-14",
        "last_statement_balance": 640.5,
        "last_statement_issue_date": "2026-11-20",
        "minimum_payment_amount": 35,
        "next_payment_due_date": "2026-12-04",
        **overrides,
    }


def _answer(answer):
    if isinstance(answer, Exception):
        raise answer
    return answer


class FakePlaid:
    """Plays back sync pages (or errors) in order and records what it was asked.

    Liabilities, recurring streams, live balances, the institution and when Plaid last reached the bank answer the
    same each time; pass an Exception to have that product refused.
    """

    def __init__(
        self,
        *,
        sync_pages: list[SyncPage | Exception] | None = None,
        item_id: str = "item-1",
        exchange_error: Exception | None = None,
        remove_error: Exception | None = None,
        liabilities: Liabilities | dict[str, Any] | Exception | None = None,
        recurring: RecurringStreams | Exception | None = None,
        balances: list[dict[str, Any]] | Exception | None = None,
        institution: InstitutionBranding | Exception | None = None,
        checked_at: dt.datetime | Exception | None = None,
        webhook_keys: dict[str, dict[str, Any]] | Exception | None = None,
    ):
        self._sync_pages = list(sync_pages or [])
        self._item_id = item_id
        self._exchange_error = exchange_error
        self._remove_error = remove_error
        if isinstance(liabilities, dict):
            # Just the liabilities block: no accounts beyond the ones the sync pages bring.
            liabilities = Liabilities(accounts=[], liabilities=liabilities)
        self._liabilities = NO_LIABILITIES if liabilities is None else liabilities
        self._recurring = RecurringStreams(inflow=[], outflow=[]) if recurring is None else recurring
        self._balances = [] if balances is None else balances
        self._institution = InstitutionBranding(logo=None, primary_color=None, url=None) if institution is None else institution
        self._checked_at = checked_at
        self.webhook_keys = {} if webhook_keys is None else webhook_keys
        self.webhook_key_calls: list[str] = []
        self.webhooks_set: list[tuple[str, str]] = []
        self.institution_calls: list[str] = []
        self.sync_cursors: list[str | None] = []
        self.removed_tokens: list[str] = []
        self.exchanged: list[str] = []
        self.balance_calls = 0

    def queue_sync_page(self, page: SyncPage | Exception) -> None:
        self._sync_pages.append(page)

    async def create_link_token(self, *, user_id: str) -> str:
        return f"link-sandbox-for-{user_id}"

    async def create_update_link_token(self, *, user_id: str, access_token: str) -> str:
        return f"link-update-for-{access_token}"

    async def exchange_public_token(self, public_token: str) -> ExchangedToken:
        self.exchanged.append(public_token)
        if self._exchange_error:
            raise self._exchange_error
        return ExchangedToken(access_token=f"access-for-{public_token}", item_id=self._item_id)

    async def sync_transactions(self, access_token: str, *, cursor: str | None) -> SyncPage:
        self.sync_cursors.append(cursor)
        if not self._sync_pages:
            raise AssertionError("No more sync pages queued")
        next_page = self._sync_pages.pop(0)
        if isinstance(next_page, Exception):
            raise next_page
        return next_page

    async def get_liabilities(self, access_token: str) -> Liabilities:
        return _answer(self._liabilities)

    async def get_recurring_transactions(self, access_token: str) -> RecurringStreams:
        return _answer(self._recurring)

    async def get_balances(self, access_token: str) -> list[dict[str, Any]]:
        self.balance_calls += 1
        return _answer(self._balances)

    async def get_institution(self, institution_id: str) -> InstitutionBranding:
        self.institution_calls.append(institution_id)
        return _answer(self._institution)

    async def get_transactions_checked_at(self, access_token: str) -> dt.datetime | None:
        return _answer(self._checked_at)

    async def remove_item(self, access_token: str) -> None:
        if self._remove_error:
            raise self._remove_error
        self.removed_tokens.append(access_token)

    async def get_webhook_verification_key(self, key_id: str) -> dict[str, Any]:
        self.webhook_key_calls.append(key_id)
        keys = _answer(self.webhook_keys)
        if key_id not in keys:
            raise PlaidError("INVALID_WEBHOOK_VERIFICATION_KEY_ID", "invalid key_id provided")
        return keys[key_id]

    async def update_item_webhook(self, access_token: str, webhook_url: str) -> None:
        self.webhooks_set.append((access_token, webhook_url))
