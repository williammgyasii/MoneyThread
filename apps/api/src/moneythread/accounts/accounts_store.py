from uuid import UUID

from sqlalchemy import Connection, select

from moneythread.accounts.models import AccountView
from moneythread.platform.tables import accounts, bank_links


def list_accounts(connection: Connection, user_id: UUID) -> list[AccountView]:
    statement = (
        select(
            accounts.c.id,
            accounts.c.bank_link_id,
            bank_links.c.institution_name,
            accounts.c.name,
            accounts.c.mask,
            accounts.c.type,
            accounts.c.subtype,
            accounts.c.current_balance,
            accounts.c.available_balance,
            accounts.c.iso_currency_code,
            accounts.c.balance_as_of,
        )
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id)
        .order_by(bank_links.c.institution_name, accounts.c.name)
    )
    return [AccountView(**row._mapping) for row in connection.execute(statement)]
