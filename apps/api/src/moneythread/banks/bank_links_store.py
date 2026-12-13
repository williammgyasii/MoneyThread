import datetime as dt
from uuid import UUID

from sqlalchemy import Connection, Row, delete, func, insert, select, update

from moneythread.banks.models import BankLink, InstitutionBranding
from moneythread.platform.tables import bank_links

_columns = (
    bank_links.c.id,
    bank_links.c.user_id,
    bank_links.c.plaid_item_id,
    bank_links.c.institution_name,
    bank_links.c.access_token_encrypted,
    bank_links.c.sync_cursor,
    bank_links.c.last_synced_at,
    bank_links.c.institution_id,
    bank_links.c.logo.is_not(None).label("has_logo"),
    bank_links.c.primary_color,
    bank_links.c.branding_checked_at,
    bank_links.c.sync_version,
    bank_links.c.plaid_checked_at,
    bank_links.c.login_needed_at,
)


def add(
    connection: Connection,
    *,
    user_id: UUID,
    plaid_item_id: str,
    institution_id: str | None,
    institution_name: str,
    access_token_encrypted: str,
) -> BankLink:
    statement = (
        insert(bank_links)
        .values(
            user_id=user_id,
            plaid_item_id=plaid_item_id,
            institution_id=institution_id,
            institution_name=institution_name,
            access_token_encrypted=access_token_encrypted,
        )
        .returning(*_columns)
    )
    return _bank_link(connection.execute(statement).one())


def list_for_user(connection: Connection, user_id: UUID) -> list[BankLink]:
    statement = select(*_columns).where(bank_links.c.user_id == user_id).order_by(bank_links.c.created_at)
    return [_bank_link(row) for row in connection.execute(statement)]


def list_all(connection: Connection) -> list[BankLink]:
    statement = select(*_columns).order_by(bank_links.c.created_at)
    return [_bank_link(row) for row in connection.execute(statement)]


def get_for_user(connection: Connection, user_id: UUID, bank_link_id: UUID) -> BankLink | None:
    statement = select(*_columns).where(bank_links.c.user_id == user_id, bank_links.c.id == bank_link_id)
    row = connection.execute(statement).one_or_none()
    return _bank_link(row) if row else None


def by_item_id(connection: Connection, plaid_item_id: str) -> BankLink | None:
    statement = select(*_columns).where(bank_links.c.plaid_item_id == plaid_item_id)
    row = connection.execute(statement).one_or_none()
    return _bank_link(row) if row else None


def logo_for_user(connection: Connection, user_id: UUID, bank_link_id: UUID) -> str | None:
    statement = select(bank_links.c.logo).where(bank_links.c.user_id == user_id, bank_links.c.id == bank_link_id)
    return connection.execute(statement).scalar_one_or_none()


def save_branding(connection: Connection, bank_link_id: UUID, branding: InstitutionBranding) -> None:
    connection.execute(
        update(bank_links)
        .where(bank_links.c.id == bank_link_id)
        .values(logo=branding.logo, primary_color=branding.primary_color, url=branding.url, branding_checked_at=func.now())
    )


def save_plaid_checked_at(connection: Connection, bank_link_id: UUID, checked_at: dt.datetime) -> None:
    connection.execute(update(bank_links).where(bank_links.c.id == bank_link_id).values(plaid_checked_at=checked_at))


def save_login_needed(connection: Connection, bank_link_id: UUID, needed: bool) -> None:
    """Marks the bank as waiting for him to sign in again, keeping the first time Plaid said so; False clears it."""
    statement = update(bank_links).where(bank_links.c.id == bank_link_id)
    if needed:
        statement = statement.where(bank_links.c.login_needed_at.is_(None)).values(login_needed_at=func.now())
    else:
        statement = statement.values(login_needed_at=None)
    connection.execute(statement)


def delete_link(connection: Connection, bank_link_id: UUID) -> None:
    connection.execute(delete(bank_links).where(bank_links.c.id == bank_link_id))


def _bank_link(row: Row) -> BankLink:
    return BankLink(
        id=row.id,
        user_id=row.user_id,
        plaid_item_id=row.plaid_item_id,
        institution_name=row.institution_name,
        access_token_encrypted=row.access_token_encrypted,
        sync_cursor=row.sync_cursor,
        last_synced_at=row.last_synced_at,
        institution_id=row.institution_id,
        has_logo=row.has_logo,
        primary_color=row.primary_color,
        branding_checked_at=row.branding_checked_at,
        sync_version=row.sync_version,
        plaid_checked_at=row.plaid_checked_at,
        login_needed_at=row.login_needed_at,
    )
