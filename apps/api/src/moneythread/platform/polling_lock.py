import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
import itertools
import time


class PollingLock:
    """One holder at a time, for a Python Worker.

    Waiters poll rather than queue on a shared future: the Workers runtime cancels a request
    that waits on another request's I/O and never runs its cleanup, so asyncio.Lock stays
    queued behind the dead waiter for good. A holder that is cancelled mid-call loses the
    lock after max_hold_seconds, the longest a request can run.
    """

    def __init__(
        self,
        *,
        poll_seconds: float = 0.01,
        max_hold_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._poll_seconds = poll_seconds
        self._max_hold_seconds = max_hold_seconds
        self._clock = clock
        self._tokens = itertools.count(1)
        self._holder: int | None = None
        self._held_since = 0.0

    async def acquire(self) -> int:
        while self._is_held():
            await asyncio.sleep(self._poll_seconds)
        token = next(self._tokens)
        self._holder = token
        self._held_since = self._clock()
        return token

    def release(self, token: int) -> None:
        if self._holder == token:
            self._holder = None

    @asynccontextmanager
    async def hold(self) -> AsyncIterator[None]:
        token = await self.acquire()
        try:
            yield
        finally:
            self.release(token)

    def _is_held(self) -> bool:
        return self._holder is not None and self._clock() - self._held_since < self._max_hold_seconds
