"""The reader's rules: listed with their clashes, previewed, saved, edited, put in order and deleted.

Every change refiles the reader's rows in the same transaction, so past rows follow the rule at once.
"""

from dataclasses import replace
from uuid import UUID

from sqlalchemy import Connection

from moneythread.categories import categories_store
from moneythread.categories.filing import clashes_with
from moneythread.categories.models import RuleDraft, RuleView
from moneythread.categories.refiling import refile
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store


class NotFound(Exception):
    """The rule, or the category it points to, isn't the reader's."""


class ArchivedCategory(ValueError):
    """A rule can't file rows into a category the picker no longer offers."""


async def load_rules(database: Database, user: User) -> list[RuleView]:
    return await database.run(lambda connection: _views(connection, user.id))


async def preview_rule(database: Database, user: User, draft: RuleDraft, *, rule_id: UUID | None = None) -> int:
    """How many rows saving `draft` (as a new rule, or over `rule_id`) would move; nothing is kept."""

    def count(connection: Connection) -> int:
        savepoint = connection.begin_nested()
        try:
            _write(connection, user.id, draft, rule_id)
            return refile(connection, user.id)
        finally:
            savepoint.rollback()

    return await database.run(count)


async def create_rule(database: Database, user: User, draft: RuleDraft) -> tuple[RuleView, int]:
    """Saves the rule last in the order; returns it and how many rows it moved."""

    def write(connection: Connection) -> tuple[RuleView, int]:
        rule_id = _write(connection, user.id, draft, None)
        moved = refile(connection, user.id)
        return _view(connection, user.id, rule_id), moved

    return await database.run(write)


async def change_rule(
    database: Database, user: User, rule_id: UUID, *, draft: dict, position: int | None = None
) -> tuple[RuleView, int]:
    """`draft` holds only what changes; `position` moves it in the order."""

    def write(connection: Connection) -> tuple[RuleView, int]:
        current = categories_store.find_rule(connection, user.id, rule_id)
        if current is None:
            raise NotFound
        if draft:
            kept = RuleDraft(field=current.field, match=current.match, value=current.value, category_id=current.category_id)
            _write(connection, user.id, replace(kept, **draft), rule_id)
        if position is not None:
            categories_store.put_rule_at(connection, user.id, rule_id, position)
        moved = refile(connection, user.id)
        return _view(connection, user.id, rule_id), moved

    return await database.run(write)


async def remove_rule(database: Database, user: User, rule_id: UUID) -> int:
    """Deletes the rule; its rows go to the next rule that matches, or back to Plaid's code. Returns how many moved."""

    def write(connection: Connection) -> int:
        if categories_store.find_rule(connection, user.id, rule_id) is None:
            raise NotFound
        categories_store.delete_rule(connection, rule_id)
        return refile(connection, user.id)

    return await database.run(write)


def _write(connection: Connection, user_id: UUID, draft: RuleDraft, rule_id: UUID | None) -> UUID:
    category = categories_store.find_category(connection, user_id, draft.category_id)
    if category is None:
        raise NotFound
    if category.archived_at is not None:
        raise ArchivedCategory
    if rule_id is None:
        return categories_store.add_rule(
            connection, user_id, field=draft.field, match=draft.match, value=draft.value, category_id=draft.category_id
        ).id
    if categories_store.find_rule(connection, user_id, rule_id) is None:
        raise NotFound
    categories_store.change_rule(connection, rule_id, field=draft.field, match=draft.match, value=draft.value, category_id=draft.category_id)
    return rule_id


def _views(connection: Connection, user_id: UUID) -> list[RuleView]:
    rules = categories_store.list_rules(connection, user_id)
    rivals = clashes_with([rule.id for rule in rules], transactions_store.clash_sets(connection, user_id))
    return [RuleView(rule=rule, clashes_with=tuple(rivals[rule.id])) for rule in rules]


def _view(connection: Connection, user_id: UUID, rule_id: UUID) -> RuleView:
    return next(view for view in _views(connection, user_id) if view.rule.id == rule_id)
