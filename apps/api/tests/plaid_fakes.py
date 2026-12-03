from typing import Any

from moneythread.adapters.plaid_client import ExchangedToken, SyncPage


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


class FakePlaid:
    """Plays back sync pages (or errors) in order and records what it was asked."""

    def __init__(
        self,
        *,
        sync_pages: list[SyncPage | Exception] | None = None,
        item_id: str = "item-1",
        exchange_error: Exception | None = None,
        remove_error: Exception | None = None,
    ):
        self._sync_pages = list(sync_pages or [])
        self._item_id = item_id
        self._exchange_error = exchange_error
        self._remove_error = remove_error
        self.sync_cursors: list[str | None] = []
        self.removed_tokens: list[str] = []
        self.exchanged: list[str] = []

    async def create_link_token(self, *, user_id: str) -> str:
        return f"link-sandbox-for-{user_id}"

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

    async def remove_item(self, access_token: str) -> None:
        if self._remove_error:
            raise self._remove_error
        self.removed_tokens.append(access_token)
