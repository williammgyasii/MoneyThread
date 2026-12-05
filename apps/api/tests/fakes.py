from typing import Any

from moneythread.platform.http import HttpResponse


class FakeHttp:
    """Answers each URL with queued responses and records every request."""

    def __init__(self):
        self.requests: list[tuple[str, str, dict[str, Any] | None]] = []
        self._responses: dict[str, list[HttpResponse]] = {}

    def answer(self, url: str, body: Any, status: int = 200) -> "FakeHttp":
        self._responses.setdefault(url, []).append(HttpResponse(status=status, body=body))
        return self

    async def get_json(self, url: str) -> HttpResponse:
        self.requests.append(("GET", url, None))
        return self._next(url)

    async def post_json(self, url: str, payload: dict[str, Any]) -> HttpResponse:
        self.requests.append(("POST", url, payload))
        return self._next(url)

    def _next(self, url: str) -> HttpResponse:
        queued = self._responses.get(url)
        if not queued:
            raise AssertionError(f"No response queued for {url}")
        return queued.pop(0) if len(queued) > 1 else queued[0]
