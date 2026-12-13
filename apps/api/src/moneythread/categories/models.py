from dataclasses import dataclass, field
import datetime as dt
from decimal import Decimal
from typing import Literal
from uuid import UUID

from moneythread.platform.weeks import Week
from moneythread.transactions.models import MerchantTotal, MonthTotal

CategoryType = Literal["income", "expense", "transfer"]
RuleField = Literal["description", "merchant"]
RuleMatch = Literal["contains", "is"]
SetBy = Literal["plaid", "rule", "you"]

CATEGORY_TYPES: tuple[CategoryType, ...] = ("income", "expense", "transfer")


@dataclass(frozen=True)
class StarterCategory:
    type: CategoryType
    name: str
    color: str
    icon: str
    # Plaid codes filed here: a top-level code brings every detailed code under it that no other category claims.
    plaid_codes: tuple[str, ...]


@dataclass(frozen=True)
class CategoryRule:
    id: UUID
    field: RuleField
    match: RuleMatch
    value: str
    category_id: UUID


@dataclass(frozen=True)
class RowToFile:
    id: UUID
    name: str
    merchant_name: str | None
    category: str | None
    category_detailed: str | None
    # Where the row is filed now, and by whom; None before it was first filed.
    category_id: UUID | None
    set_by: SetBy | None
    rule_clash: tuple[UUID, ...] | None = None


@dataclass(frozen=True)
class Filing:
    category_id: UUID
    set_by: SetBy
    # Every rule that matched, when more than one did: the first won, and the reader should know about the overlap.
    rule_clash: tuple[UUID, ...] | None


@dataclass(frozen=True)
class Category:
    id: UUID
    type: CategoryType
    name: str
    color: str
    icon: str
    position: int
    archived_at: dt.datetime | None
    monthly_budget: Decimal | None = None


@dataclass(frozen=True)
class RuleDraft:
    field: RuleField
    match: RuleMatch
    value: str
    category_id: UUID


@dataclass(frozen=True)
class RuleView:
    """A rule as the Rules list shows it: with the rules that match the same rows, so the overlap can be fixed."""

    rule: CategoryRule
    clashes_with: tuple[UUID, ...]


@dataclass(frozen=True)
class Change:
    """The latest month asked about against the month before it."""

    month: dt.date
    amount: Decimal
    previous_month: dt.date
    previous_amount: Decimal


@dataclass(frozen=True)
class CategorySummary:
    """One category in the months asked about: its figures, a bar per month, its biggest merchants, and the change."""

    total: Decimal
    count: int
    average: Decimal
    months: list[MonthTotal]
    merchants: list[MerchantTotal]
    change: Change
    # A bar per week, when exactly one month is asked about; none otherwise.
    weeks: list["WeekBar"] = field(default_factory=list)


@dataclass(frozen=True)
class WeekBar:
    week: Week
    total: Decimal
    count: int
