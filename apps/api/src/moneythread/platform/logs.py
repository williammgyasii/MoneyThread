import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

# One dict per request, changed in place: FastAPI runs some dependencies on a copy of the context, and a copy still
# points at the same dict.
_request: ContextVar[dict | None] = ContextVar("log_request_fields", default=None)


def log(event: str, *, level: Literal["info", "warning", "error"] = "info", **fields) -> None:
    # Workers Logs indexes JSON lines written to stdout.
    print(json.dumps({"level": level, "event": event, **(_request.get() or {}), **fields}))


@contextmanager
def request_fields(**fields) -> Iterator[None]:
    """Every line logged inside carries these, and whatever `bind` adds later in the same request."""
    token = _request.set(dict(fields))
    try:
        yield
    finally:
        _request.reset(token)


async def fields_per_request(request, call_next):
    """HTTP middleware: each request's lines carry Cloudflare's id for it, which its own request log shows too."""
    with request_fields(request_id=request.headers.get("cf-ray")):
        return await call_next(request)


def bind(**fields) -> None:
    """Adds fields to the rest of this request's lines; outside a request it does nothing."""
    bound = _request.get()
    if bound is not None:
        bound.update(fields)
