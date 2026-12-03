from dataclasses import dataclass
from typing import Any

from moneythread.adapters.http import Http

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


class PlaidClient:
    """The few Plaid endpoints we use, as JSON over HTTPS (Plaid's SDK doesn't run on Workers)."""

    def __init__(self, *, client_id: str, secret: str, environment: str, http: Http, redirect_uri: str | None = None):
        if environment not in BASE_URLS:
            raise ValueError(f"Unknown Plaid environment: {environment}")
        self._base_url = BASE_URLS[environment]
        self._credentials = {"client_id": client_id, "secret": secret}
        self._http = http
        self._redirect_uri = redirect_uri

    async def create_link_token(self, *, user_id: str) -> str:
        payload: dict[str, Any] = {
            "client_name": "MoneyThread",
            "language": "en",
            "country_codes": ["US"],
            "user": {"client_user_id": user_id},
            "products": ["transactions"],
            "transactions": {"days_requested": 730},
        }
        # OAuth banks (Chase, Capital One…) send the person back here; Plaid only accepts URIs
        # registered in its dashboard.
        if self._redirect_uri:
            payload["redirect_uri"] = self._redirect_uri
        body = await self._post("/link/token/create", payload)
        return body["link_token"]

    async def exchange_public_token(self, public_token: str) -> ExchangedToken:
        body = await self._post("/item/public_token/exchange", {"public_token": public_token})
        return ExchangedToken(access_token=body["access_token"], item_id=body["item_id"])

    async def sync_transactions(self, access_token: str, *, cursor: str | None) -> SyncPage:
        payload: dict[str, Any] = {"access_token": access_token, "count": 500}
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

    async def remove_item(self, access_token: str) -> None:
        await self._post("/item/remove", {"access_token": access_token})

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = await self._http.post_json(f"{self._base_url}{path}", {**self._credentials, **payload})
        if response.status != 200:
            body = response.body if isinstance(response.body, dict) else {}
            raise PlaidError(body.get("error_code", f"HTTP_{response.status}"), body.get("error_message", ""))
        return response.body
