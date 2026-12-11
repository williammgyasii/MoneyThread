"""The reader shapes their list: adds, renames, recolours, moves, puts in order and archives categories."""

import datetime as dt
from uuid import UUID

from sqlalchemy import Connection

from moneythread.categories import categories_store
from moneythread.categories.models import CategoryType
from moneythread.categories.refiling import ensure_starter
from moneythread.categories.starter import FALLBACK_CODE
from moneythread.platform.database import Database
from moneythread.platform.models import User

NEW_CATEGORY_COLOR = "#a8a29e"
NEW_CATEGORY_ICON = "circle"


class NotFound(Exception):
    """The category isn't the reader's."""


class InUse(Exception):
    """Something still files into it: a row, a rule or a Plaid code."""


class NameTaken(Exception):
    """Another of the reader's categories already has the name."""


class FallbackCategory(Exception):
    """The category rows go to when nothing else fits can't be archived."""


async def create_category(
    database: Database, user: User, *, type: CategoryType, name: str, color: str | None = None, icon: str | None = None
) -> UUID:
    """Last among the reader's categories of its type."""

    def write(connection: Connection) -> UUID:
        ensure_starter(connection, user.id)
        if categories_store.category_name_taken(connection, user.id, name):
            raise NameTaken
        return categories_store.add_category(
            connection, user.id, type=type, name=name.strip(), color=color or NEW_CATEGORY_COLOR, icon=icon or NEW_CATEGORY_ICON
        )

    return await database.run(write)


async def change_category(
    database: Database,
    user: User,
    category_id: UUID,
    *,
    name: str | None = None,
    color: str | None = None,
    icon: str | None = None,
    type: CategoryType | None = None,
    position: int | None = None,
    archived: bool | None = None,
) -> None:
    """A move to another type puts it last there unless `position` says where."""

    def write(connection: Connection) -> None:
        category = categories_store.find_category(connection, user.id, category_id)
        if category is None:
            raise NotFound
        if name is not None and categories_store.category_name_taken(connection, user.id, name, except_id=category_id):
            raise NameTaken
        values: dict = {key: value for key, value in (("color", color), ("icon", icon)) if value is not None}
        if name is not None:
            values["name"] = name.strip()
        if archived and categories_store.plaid_map(connection, user.id).get(FALLBACK_CODE) == category_id:
            raise FallbackCategory
        if archived is not None:
            values["archived_at"] = dt.datetime.now(dt.UTC) if archived else None
        moved = type is not None and type != category.type
        if moved:
            values["type"] = type
        categories_store.change_category(connection, category_id, values)
        if position is not None or moved:
            categories_store.put_category_at(connection, user.id, category_id, position)

    await database.run(write)


async def remove_category(database: Database, user: User, category_id: UUID) -> None:
    """Only one nothing files into goes, so no row loses its category and no Plaid code loses its home."""

    def write(connection: Connection) -> None:
        if categories_store.find_category(connection, user.id, category_id) is None:
            raise NotFound
        if categories_store.category_in_use(connection, category_id):
            raise InUse
        categories_store.delete_category(connection, category_id)

    await database.run(write)
