from decimal import Decimal
from uuid import UUID

from sqlalchemy import Connection, Table, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from moneythread.categories.models import (
    CATEGORY_TYPES,
    Category,
    CategoryRule,
    CategoryType,
    RuleField,
    RuleMatch,
    StarterCategory,
)
from moneythread.platform.tables import categories, category_rules, plaid_category_map, transactions

CATEGORY_COLUMNS = (
    categories.c.id,
    categories.c.type,
    categories.c.name,
    categories.c.color,
    categories.c.icon,
    categories.c.position,
    categories.c.archived_at,
    categories.c.monthly_budget,
)


def has_categories(connection: Connection, user_id: UUID) -> bool:
    return connection.execute(select(categories.c.id).where(categories.c.user_id == user_id).limit(1)).first() is not None


def add_starter(connection: Connection, user_id: UUID, starter: tuple[StarterCategory, ...]) -> None:
    """Adds what's missing of `starter`, by name, so two callers at once both end with one copy."""
    positions = {kind: [category for category in starter if category.type == kind] for kind in CATEGORY_TYPES}
    connection.execute(
        insert(categories)
        .values(
            [
                {
                    "user_id": user_id,
                    "type": category.type,
                    "name": category.name,
                    "color": category.color,
                    "icon": category.icon,
                    "position": positions[category.type].index(category),
                }
                for category in starter
            ]
        )
        .on_conflict_do_nothing(index_elements=["user_id", "name"])
    )
    ids = {row.name: row.id for row in connection.execute(select(categories.c.name, categories.c.id).where(categories.c.user_id == user_id))}
    connection.execute(
        insert(plaid_category_map)
        .values(
            [
                {"user_id": user_id, "plaid_code": code, "category_id": ids[category.name]}
                for category in starter
                for code in category.plaid_codes
            ]
        )
        .on_conflict_do_nothing(index_elements=["user_id", "plaid_code"])
    )


def plaid_map(connection: Connection, user_id: UUID) -> dict[str, UUID]:
    statement = select(plaid_category_map.c.plaid_code, plaid_category_map.c.category_id).where(plaid_category_map.c.user_id == user_id)
    return {row.plaid_code: row.category_id for row in connection.execute(statement)}


def list_categories(connection: Connection, user_id: UUID) -> list[Category]:
    """Every category, archived ones too, in the reader's order within each type."""
    statement = select(*CATEGORY_COLUMNS).where(categories.c.user_id == user_id).order_by(categories.c.position, categories.c.name)
    return [Category(**row._mapping) for row in connection.execute(statement)]


def list_rules(connection: Connection, user_id: UUID) -> list[CategoryRule]:
    """In the reader's order: the first that matches a row files it."""
    statement = (
        select(category_rules.c.id, category_rules.c.field, category_rules.c.match, category_rules.c.value, category_rules.c.category_id)
        .where(category_rules.c.user_id == user_id)
        .order_by(category_rules.c.position, category_rules.c.created_at, category_rules.c.id)
    )
    return [CategoryRule(**row._mapping) for row in connection.execute(statement)]


def add_rule(
    connection: Connection, user_id: UUID, *, field: RuleField, match: RuleMatch, value: str, category_id: UUID
) -> CategoryRule:
    """Last in the reader's order."""
    last = select(func.coalesce(func.max(category_rules.c.position) + 1, 0)).where(category_rules.c.user_id == user_id)
    row = connection.execute(
        insert(category_rules)
        .values(user_id=user_id, field=field, match=match, value=value.strip(), category_id=category_id, position=last.scalar_subquery())
        .returning(category_rules.c.id, category_rules.c.field, category_rules.c.match, category_rules.c.value, category_rules.c.category_id)
    ).one()
    return CategoryRule(**row._mapping)


def find_rule(connection: Connection, user_id: UUID, rule_id: UUID) -> CategoryRule | None:
    statement = select(category_rules.c.id, category_rules.c.field, category_rules.c.match, category_rules.c.value, category_rules.c.category_id).where(
        category_rules.c.user_id == user_id, category_rules.c.id == rule_id
    )
    row = connection.execute(statement).one_or_none()
    return None if row is None else CategoryRule(**row._mapping)


def change_rule(connection: Connection, rule_id: UUID, *, field: RuleField, match: RuleMatch, value: str, category_id: UUID) -> None:
    connection.execute(
        update(category_rules)
        .where(category_rules.c.id == rule_id)
        .values(field=field, match=match, value=value.strip(), category_id=category_id)
    )


def delete_rule(connection: Connection, rule_id: UUID) -> None:
    connection.execute(delete(category_rules).where(category_rules.c.id == rule_id))


def put_rule_at(connection: Connection, user_id: UUID, rule_id: UUID, position: int) -> None:
    """Moves the rule to `position` in the reader's order, and numbers their rules again."""
    siblings = select(category_rules.c.id).where(category_rules.c.user_id == user_id)
    ordered = siblings.order_by(category_rules.c.position, category_rules.c.created_at, category_rules.c.id)
    _put_at(connection, category_rules, ordered, rule_id, position)


def find_category(connection: Connection, user_id: UUID, category_id: UUID) -> Category | None:
    statement = select(*CATEGORY_COLUMNS).where(categories.c.user_id == user_id, categories.c.id == category_id)
    row = connection.execute(statement).one_or_none()
    return None if row is None else Category(**row._mapping)


def category_name_taken(connection: Connection, user_id: UUID, name: str, *, except_id: UUID | None = None) -> bool:
    statement = select(categories.c.id).where(
        categories.c.user_id == user_id, _same_name(categories.c.name, name), categories.c.id.is_distinct_from(except_id)
    )
    return connection.execute(statement.limit(1)).first() is not None


def add_category(connection: Connection, user_id: UUID, *, type: CategoryType, name: str, color: str, icon: str) -> UUID:
    """Last among the reader's categories of its type."""
    last = select(func.coalesce(func.max(categories.c.position) + 1, 0)).where(categories.c.user_id == user_id, categories.c.type == type)
    statement = (
        insert(categories)
        .values(user_id=user_id, type=type, name=name, color=color, icon=icon, position=last.scalar_subquery())
        .returning(categories.c.id)
    )
    return connection.execute(statement).scalar_one()


def change_category(connection: Connection, category_id: UUID, values: dict) -> None:
    if values:
        connection.execute(update(categories).where(categories.c.id == category_id).values(**values))


def put_category_at(connection: Connection, user_id: UUID, category_id: UUID, position: int | None) -> None:
    """Moves the category to `position` among the reader's categories of its type (None: last), and numbers them again."""
    kind = select(categories.c.type).where(categories.c.id == category_id).scalar_subquery()
    siblings = select(categories.c.id).where(categories.c.user_id == user_id, categories.c.type == kind)
    _put_at(connection, categories, siblings.order_by(categories.c.position, categories.c.name), category_id, position)


def set_monthly_budget(connection: Connection, category_id: UUID, amount: Decimal | None) -> None:
    connection.execute(update(categories).where(categories.c.id == category_id).values(monthly_budget=amount))


def category_in_use(connection: Connection, category_id: UUID) -> bool:
    """A row is filed in it, a rule files into it, or a Plaid code maps to it."""
    used = or_(
        exists().where(transactions.c.category_id == category_id),
        exists().where(category_rules.c.category_id == category_id),
        exists().where(plaid_category_map.c.category_id == category_id),
    )
    return connection.execute(select(used)).scalar_one()


def delete_category(connection: Connection, category_id: UUID) -> None:
    connection.execute(delete(categories).where(categories.c.id == category_id))


def _put_at(connection: Connection, table: Table, siblings, moved: UUID, position: int | None) -> None:
    order = [row_id for row_id in connection.execute(siblings).scalars() if row_id != moved]
    order.insert(len(order) if position is None else max(0, min(position, len(order))), moved)
    for index, row_id in enumerate(order):
        connection.execute(update(table).where(table.c.id == row_id).values(position=index))


def _same_name(column, name: str):
    return func.lower(func.trim(column)) == name.strip().lower()
