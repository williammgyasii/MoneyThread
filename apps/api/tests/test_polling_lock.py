import asyncio

import pytest

from moneythread.adapters.polling_lock import PollingLock

pytestmark = pytest.mark.anyio


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def start_and_abandon(coroutine):
    """Runs a coroutine to its first await and never resumes it: the Workers runtime
    does this to a request it cancels, so its `finally` blocks never run."""
    coroutine.send(None)
    return coroutine


async def test_when_two_callers_overlap_then_the_second_waits_for_the_first():
    lock = PollingLock(poll_seconds=0.001)
    events = []

    async def use(name):
        async with lock.hold():
            events.append(f"{name} in")
            await asyncio.sleep(0.01)
            events.append(f"{name} out")

    await asyncio.gather(use("a"), use("b"))

    assert events in (["a in", "a out", "b in", "b out"], ["b in", "b out", "a in", "a out"])


async def test_when_a_waiter_is_abandoned_then_later_callers_still_get_the_lock():
    lock = PollingLock(poll_seconds=0.001)
    token = await lock.acquire()
    abandoned = start_and_abandon(lock.acquire())

    lock.release(token)

    await asyncio.wait_for(lock.acquire(), timeout=1)
    assert abandoned is not None


async def test_when_the_holder_raises_then_the_lock_is_released():
    lock = PollingLock(poll_seconds=0.001)

    with pytest.raises(RuntimeError):
        async with lock.hold():
            raise RuntimeError("query failed")

    await asyncio.wait_for(lock.acquire(), timeout=1)


async def test_when_the_holder_is_abandoned_then_the_lock_frees_after_max_hold():
    clock = FakeClock()
    lock = PollingLock(poll_seconds=0.001, max_hold_seconds=30, clock=clock)
    await lock.acquire()

    with pytest.raises(TimeoutError):
        await asyncio.wait_for(lock.acquire(), timeout=0.05)

    clock.now = 31
    await asyncio.wait_for(lock.acquire(), timeout=1)


async def test_when_an_expired_holder_finally_leaves_then_it_does_not_free_the_new_holder():
    clock = FakeClock()
    lock = PollingLock(poll_seconds=0.001, max_hold_seconds=30, clock=clock)
    expired = await lock.acquire()
    clock.now = 31
    await lock.acquire()

    lock.release(expired)

    with pytest.raises(TimeoutError):
        await asyncio.wait_for(lock.acquire(), timeout=0.05)
