from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from uuid import UUID

from moneythread.banks.models import BankLink


@dataclass(frozen=True)
class AccountView:
    id: UUID
    bank_link_id: UUID
    institution_name: str
    name: str
    mask: str | None
    type: str
    subtype: str | None
    current_balance: Decimal | None
    available_balance: Decimal | None
    iso_currency_code: str | None
    balance_as_of: dt.datetime | None


@dataclass(frozen=True)
class Ledger:
    bank_links: list[BankLink]
    accounts: list[AccountView]
