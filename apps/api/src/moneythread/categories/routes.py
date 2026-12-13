from contextlib import contextmanager
import datetime as dt
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints

from moneythread.categories import editing, ruling
from moneythread.categories.summary import load_summary
from moneythread.categories.totals import load_totals
from moneythread.categories.listing import load_categories
from moneythread.categories.models import CATEGORY_TYPES, Category, CategorySummary, CategoryType, RuleDraft, RuleField, RuleMatch, RuleView
from moneythread.deps import get_current_user, get_database
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money
from moneythread.platform.money_json import month as month_json
from moneythread.platform.months import Months, first_days, reader_today
from moneythread.transactions.models import CategoryTotal

router = APIRouter(prefix="/api")

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
Icon = Annotated[str, StringConstraints(min_length=1, max_length=40)]
Position = Annotated[int, Field(ge=0)]


class NewCategory(BaseModel):
    type: CategoryType
    name: Name
    color: Color | None = None
    icon: Icon | None = None


RuleValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class NewRule(BaseModel):
    field: RuleField
    match: RuleMatch
    value: RuleValue
    category_id: UUID


class RulePreview(NewRule):
    # The rule this would replace; none for a new one.
    id: UUID | None = None


class RuleChange(BaseModel):
    field: RuleField | None = None
    match: RuleMatch | None = None
    value: RuleValue | None = None
    category_id: UUID | None = None
    position: Position | None = None


class CategoryChange(BaseModel):
    name: Name | None = None
    color: Color | None = None
    icon: Icon | None = None
    type: CategoryType | None = None
    position: Position | None = None
    archived: bool | None = None


@router.get("/categories")
async def get_categories(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """The reader's categories, archived ones too: income, expense, then transfer, each in the reader's order."""
    return categories_json(await load_categories(database, user))


@router.get("/categories/totals")
async def get_category_totals(
    month: Months = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Per type, what its settled rows add up to in the months asked for (`month=2026-12&month=2026-11`; none: all
    of them), and each category's total and count, biggest first. Money out is negative."""
    return totals_json(await load_totals(database, user, first_days(month)))


@router.get("/categories/{category_id}/summary")
async def get_category_summary(
    category_id: UUID,
    month: Months = None,
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """One category in the months asked for (none: all of them): total, count and average per row, a bar for each of
    the six months ending at the latest one, its five biggest merchants, and the latest month against the one before.
    Settled rows only; 404 when the category isn't the reader's."""
    summary = await load_summary(database, user, category_id, first_days(month), reader_today(today))
    if summary is None:
        raise HTTPException(status_code=404)
    return summary_json(summary)


@router.post("/categories", status_code=201)
async def post_category(category: NewCategory, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Adds a category, last in its type; 409 when another of the reader's categories has the name."""
    with _answered():
        category_id = await editing.create_category(
            database, user, type=category.type, name=category.name, color=category.color, icon=category.icon
        )
    return {"id": str(category_id)}


@router.patch("/categories/{category_id}")
async def patch_category(
    category_id: UUID, change: CategoryChange, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """Renames, recolours, moves to another type or place, or archives a category; its rows stay in it."""
    with _answered():
        await editing.change_category(database, user, category_id, **change.model_dump(exclude_none=True))
    return {"id": str(category_id)}


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: UUID, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> Response:
    """Removes a category nothing files into; 409 while a row, a rule or a Plaid code still does."""
    with _answered():
        await editing.remove_category(database, user, category_id)
    return Response(status_code=204)


@router.get("/category-rules")
async def get_category_rules(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """The reader's rules in order; the first that matches a row files it. `clashes_with` names the others that match the same rows."""
    return {"rules": [rule_json(view) for view in await ruling.load_rules(database, user)]}


@router.post("/category-rules/preview")
async def preview_category_rule(draft: RulePreview, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """How many rows saving this rule would move, before it is saved."""
    with _answered():
        moves = await ruling.preview_rule(database, user, _draft(draft), rule_id=draft.id)
    return {"moves": moves}


@router.post("/category-rules", status_code=201)
async def post_category_rule(rule: NewRule, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Saves a rule last in the order and files every row it matches, except the ones the reader filed by hand."""
    with _answered():
        view, moved = await ruling.create_rule(database, user, _draft(rule))
    return {"rule": rule_json(view), "moved": moved}


@router.patch("/category-rules/{rule_id}")
async def patch_category_rule(
    rule_id: UUID, change: RuleChange, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """Edits a rule or moves it in the order; the rows follow."""
    draft = change.model_dump(exclude_none=True, exclude={"position"})
    with _answered():
        view, moved = await ruling.change_rule(database, user, rule_id, draft=draft, position=change.position)
    return {"rule": rule_json(view), "moved": moved}


@router.delete("/category-rules/{rule_id}")
async def delete_category_rule(rule_id: UUID, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Deletes a rule; its rows go to the next rule that matches, or back to Plaid's code."""
    with _answered():
        moved = await ruling.remove_rule(database, user, rule_id)
    return {"moved": moved}


def rule_json(view: RuleView) -> dict:
    rule = view.rule
    return {
        "id": str(rule.id),
        "field": rule.field,
        "match": rule.match,
        "value": rule.value,
        "category_id": str(rule.category_id),
        "clashes_with": [str(other) for other in view.clashes_with],
    }


def _draft(rule: NewRule) -> RuleDraft:
    return RuleDraft(field=rule.field, match=rule.match, value=rule.value, category_id=rule.category_id)


@contextmanager
def _answered():
    try:
        yield
    except (editing.NotFound, ruling.NotFound) as error:
        raise HTTPException(404, "no such category or rule") from error
    except ruling.ArchivedCategory as error:
        raise HTTPException(422, "that category is archived") from error
    except editing.InUse as error:
        raise HTTPException(409, "something still files into it") from error
    except editing.NameTaken as error:
        raise HTTPException(409, "that name is already used") from error
    except editing.FallbackCategory as error:
        raise HTTPException(409, "Other catches rows nothing else fits") from error


def categories_json(listed: list[Category]) -> dict:
    return {"types": [{"type": kind, "categories": [category_json(c) for c in listed if c.type == kind]} for kind in CATEGORY_TYPES]}


def category_json(category: Category) -> dict:
    return {
        "id": str(category.id),
        "name": category.name,
        "color": category.color,
        "icon": category.icon,
        "archived": category.archived_at is not None,
    }


def summary_json(summary: CategorySummary) -> dict:
    change = summary.change
    return {
        "total": money(summary.total),
        "count": summary.count,
        "average": money(summary.average),
        "months": [{"month": month_json(bar.month), "total": money(bar.total), "count": bar.count} for bar in summary.months],
        "merchants": [{"name": m.name, "total": money(m.total), "count": m.count} for m in summary.merchants],
        "weeks": [
            {"start": bar.week.start.isoformat(), "end": bar.week.end.isoformat(), "total": money(bar.total), "count": bar.count}
            for bar in summary.weeks
        ],
        "change": {
            "month": month_json(change.month),
            "amount": money(change.amount),
            "previous_month": month_json(change.previous_month),
            "previous_amount": money(change.previous_amount),
        },
    }


def totals_json(totals: list[CategoryTotal]) -> dict:
    return {
        "types": [
            {
                "type": kind,
                "total": money(sum((t.total for t in totals if t.type == kind), Decimal("0"))),
                "categories": [{"id": str(t.category_id), "total": money(t.total), "count": t.count} for t in totals if t.type == kind],
            }
            for kind in CATEGORY_TYPES
        ]
    }
