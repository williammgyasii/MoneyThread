from dataclasses import dataclass
import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class Pingable(Protocol):
    async def ping(self) -> None: ...


@dataclass(frozen=True)
class HealthReport:
    ok: bool
    database: str


async def check_health(database: Pingable) -> HealthReport:
    try:
        await database.ping()
    except Exception:
        logger.exception("Database ping failed")
        return HealthReport(ok=False, database="down")
    return HealthReport(ok=True, database="up")
