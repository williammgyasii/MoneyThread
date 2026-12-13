from dataclasses import dataclass
import datetime as dt
from typing import Any

from moneythread.banks.models import InstitutionBranding
from moneythread.platform.http import Http

BASE_URLS = {
    "sandbox": "https://sandbox.plaid.com",
    "production": "https://production.plaid.com",
}


class PlaidError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class ExchangedToken:
    access_token: str
    item_id: str


@dataclass(frozen=True)
class SyncPage:
    added: list[dict[str, Any]]
    modified: list[dict[str, Any]]
    removed_ids: list[str]
    accounts: list[dict[str, Any]]
    next_cursor: str
    has_more: bool
    update_status: str | None


@dataclass(frozen=True)
class Liabilities:
    # Every account on the bank, loans included: /transactions/sync leaves out accounts with no transactions.
    accounts: list[dict[str, Any]]
    liabilities: dict[str, Any]


@dataclass(frozen=True)
class RecurringStreams:
    inflow: list[dict[str, Any]]
    outflow: list[dict[str, Any]]


class PlaidClient:
    """The few Plaid endpoints we use, as JSON over HTTPS (Plaid's SDK doesn't run on Workers)."""

    def __init__(
        self,
        *,
        client_id: str,
        secret: str,
        environment: str,
        http: Http,
        redirect_uri: str | None = None,
        webhook_url: str | None = None,
    ):
        if environment not in BASE_URLS:
            raise ValueError(f"Unknown Plaid environment: {environment}")
        self._base_url = BASE_URLS[environment]
        self._credentials = {"client_id": client_id, "secret": secret}
        self._http = http
        self._redirect_uri = redirect_uri
        self._webhook_url = webhook_url

    async def create_link_token(self, *, user_id: str) -> str:
        payload: dict[str, Any] = {
            "client_name": "MoneyThread",
            "language": "en",
            "country_codes": ["US"],
            "user": {"client_user_id": user_id},
            "products": ["transactions"],
            # Optional: a bank with no credit cards or loans still links.
            "optional_products": ["liabilities"],
            "transactions": {"days_requested": 730},
        }
        return await self._link_token(payload)

    async def create_update_link_token(self, *, user_id: str, access_token: str) -> str:
        """Link in update mode: he signs in to a linked bank again; the access token stays the same."""
        payload: dict[str, Any] = {
            "client_name": "MoneyThread",
            "language": "en",
            "country_codes": ["US"],
            "user": {"client_user_id": user_id},
            # Update mode takes no products and no product settings.
            "access_token": access_token,
        }
        return await self._link_token(payload)

    async def _link_token(self, payload: dict[str, Any]) -> str:
        # OAuth banks (Chase, Capital One…) send the person back here; Plaid only accepts URIs
        # registered in its dashboard.
        if self._redirect_uri:
            payload["redirect_uri"] = self._redirect_uri
        if self._webhook_url:
            payload["webhook"] = self._webhook_url
        body = await self._post("/link/token/create", payload)
        return body["link_token"]

    async def exchange_public_token(self, public_token: str) -> ExchangedToken:
        body = await self._post("/item/public_token/exchange", {"public_token": public_token})
        return ExchangedToken(access_token=body["access_token"], item_id=body["item_id"])

    async def sync_transactions(self, access_token: str, *, cursor: str | None) -> SyncPage:
        payload: dict[str, Any] = {"access_token": access_token, "count": 500, "options": {"include_original_description": True}}
        if cursor:
            payload["cursor"] = cursor
        body = await self._post("/transactions/sync", payload)
        return SyncPage(
            added=body["added"],
            modified=body["modified"],
            removed_ids=[removed["transaction_id"] for removed in body["removed"]],
            accounts=body["accounts"],
            next_cursor=body["next_cursor"],
            has_more=body["has_more"],
            update_status=body.get("transactions_update_status"),
        )

    async def get_liabilities(self, access_token: str) -> Liabilities:
        body = await self._post("/liabilities/get", {"access_token": access_token})
        return Liabilities(accounts=body["accounts"], liabilities=body["liabilities"])

    async def get_recurring_transactions(self, access_token: str) -> RecurringStreams:
        body = await self._post("/transactions/recurring/get", {"access_token": access_token})
        return RecurringStreams(inflow=body["inflow_streams"], outflow=body["outflow_streams"])

    async def get_balances(self, access_token: str) -> list[dict[str, Any]]:
        """Live balances, asked of the bank now (charged per call), not the ones cached at the last sync."""
        body = await self._post("/accounts/balance/get", {"access_token": access_token})
        return body["accounts"]

    async def get_institution(self, institution_id: str) -> InstitutionBranding:
        body = await self._post(
            "/institutions/get_by_id",
            {"institution_id": institution_id, "country_codes": ["US"], "options": {"include_optional_metadata": True}},
        )
        institution = body["institution"]
        return InstitutionBranding(
            logo=institution.get("logo"), primary_color=institution.get("primary_color"), url=institution.get("url")
        )

    async def get_transactions_checked_at(self, access_token: str) -> dt.datetime | None:
        """When Plaid last reached the bank for transactions, new data or not (/item/get, free); None if it hasn't."""
        body = await self._post("/item/get", {"access_token": access_token})
        stamp = ((body.get("status") or {}).get("transactions") or {}).get("last_successful_update")
        return dt.datetime.fromisoformat(stamp) if stamp else None

    async def remove_item(self, access_token: str) -> None:
        await self._post("/item/remove", {"access_token": access_token})

    async def get_webhook_verification_key(self, key_id: str) -> dict[str, Any]:
        """The public key (a JWK) Plaid signed a webhook with."""
        body = await self._post("/webhook_verification_key/get", {"key_id": key_id})
        return body["key"]

    async def update_item_webhook(self, access_token: str, webhook_url: str) -> None:
        await self._post("/item/webhook/update", {"access_token": access_token, "webhook": webhook_url})

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = await self._http.post_json(f"{self._base_url}{path}", {**self._credentials, **payload})
        if response.status != 200:
            body = response.body if isinstance(response.body, dict) else {}
            raise PlaidError(body.get("error_code", f"HTTP_{response.status}"), body.get("error_message", ""))
        return response.body
