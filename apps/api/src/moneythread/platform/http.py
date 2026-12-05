from dataclasses import dataclass
import json
from typing import Any, Protocol


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: Any


class Http(Protocol):
    async def get_json(self, url: str) -> HttpResponse: ...

    async def post_json(self, url: str, payload: dict[str, Any]) -> HttpResponse: ...


class WorkersHttp:
    """Outbound HTTPS from a Python Worker: httpx and raw SSL sockets don't work there."""

    async def get_json(self, url: str) -> HttpResponse:
        return await self._send(url, method="GET")

    async def post_json(self, url: str, payload: dict[str, Any]) -> HttpResponse:
        return await self._send(
            url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload)
        )

    async def _send(self, url: str, **options: Any) -> HttpResponse:
        from workers import fetch

        response = await fetch(url, **options)
        return HttpResponse(status=response.status, body=json.loads(await response.text()))
