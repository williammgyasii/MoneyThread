from dataclasses import dataclass
from uuid import UUID

from moneythread.adapters import bank_links_store
from moneythread.adapters.database import Database
from moneythread.adapters.plaid_client import PlaidError
from moneythread.domain import BankLink, User
from moneythread.services.ports import Cipher, Plaid
from moneythread.services.syncing import SyncSummary, sync_bank_link


@dataclass(frozen=True)
class LinkedBank:
    bank_link: BankLink
    sync: SyncSummary


async def create_link_token(plaid: Plaid, user: User) -> str:
    return await plaid.create_link_token(user_id=str(user.id))


async def link_bank(
    plaid: Plaid,
    cipher: Cipher,
    database: Database,
    user: User,
    *,
    public_token: str,
    institution_id: str | None,
    institution_name: str,
    **sync_options,
) -> LinkedBank:
    exchanged = await plaid.exchange_public_token(public_token)
    sealed = cipher.encrypt(exchanged.access_token)
    bank_link = await database.run(
        lambda connection: bank_links_store.add(
            connection,
            user_id=user.id,
            plaid_item_id=exchanged.item_id,
            institution_id=institution_id,
            institution_name=institution_name,
            access_token_encrypted=sealed,
        )
    )
    sync = await sync_bank_link(plaid, cipher, database, bank_link, wait_for_first_data=True, **sync_options)
    synced = await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, bank_link.id))
    return LinkedBank(bank_link=synced or bank_link, sync=sync)


async def unlink_bank(plaid: Plaid, cipher: Cipher, database: Database, user: User, bank_link_id: UUID) -> bool:
    """Tells Plaid to forget the bank, then deletes it with its accounts and transactions."""
    bank_link = await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, bank_link_id))
    if bank_link is None:
        return False
    try:
        await plaid.remove_item(cipher.decrypt(bank_link.access_token_encrypted))
    except PlaidError as error:
        if error.code != "ITEM_NOT_FOUND":
            raise
    await database.run(lambda connection: bank_links_store.delete_link(connection, bank_link.id))
    return True


async def sync_all(plaid: Plaid, cipher: Cipher, database: Database, user: User) -> SyncSummary:
    bank_links = await database.run(lambda connection: bank_links_store.list_for_user(connection, user.id))
    total = SyncSummary(accounts=0, upserted=0, removed=0)
    for bank_link in bank_links:
        summary = await sync_bank_link(plaid, cipher, database, bank_link)
        total = SyncSummary(
            accounts=total.accounts + summary.accounts,
            upserted=total.upserted + summary.upserted,
            removed=total.removed + summary.removed,
        )
    return total
