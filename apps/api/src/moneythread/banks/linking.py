import base64
from dataclasses import dataclass
from uuid import UUID

from moneythread.banks import bank_links_store
from moneythread.banks.models import BankLink
from moneythread.banks.plaid_client import PlaidError
from moneythread.banks.ports import Cipher, Plaid
from moneythread.banks.syncing import LOGIN_REQUIRED, SyncSummary, sync_bank_link, sync_bank_links
from moneythread.platform.database import Database
from moneythread.platform.models import User


@dataclass(frozen=True)
class LinkedBank:
    bank_link: BankLink
    sync: SyncSummary


@dataclass(frozen=True)
class NotSynced:
    bank_link_id: UUID
    institution_name: str
    # Plaid wants him to sign in to the bank again; waiting won't fix it, reconnecting will.
    needs_login: bool


@dataclass(frozen=True)
class Refreshed:
    total: SyncSummary
    not_synced: list[NotSynced]


async def create_link_token(plaid: Plaid, user: User) -> str:
    return await plaid.create_link_token(user_id=str(user.id))


async def create_reconnect_token(plaid: Plaid, cipher: Cipher, database: Database, user: User, bank_link_id: UUID) -> str | None:
    """A link token for signing in to one of his banks again; None when the bank isn't his."""
    bank_link = await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, bank_link_id))
    if bank_link is None:
        return None
    return await plaid.create_update_link_token(user_id=str(user.id), access_token=cipher.decrypt(bank_link.access_token_encrypted))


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
    bank_sync = await sync_bank_link(plaid, cipher, database, bank_link, live_balances=True, wait_for_first_data=True, **sync_options)
    synced = await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, bank_link.id))
    return LinkedBank(bank_link=synced or bank_link, sync=bank_sync.summary)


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


async def sync_all(plaid: Plaid, cipher: Cipher, database: Database, user: User) -> Refreshed:
    """Every bank of his, each on its own; the ones Plaid refused are named, so the rest still count as refreshed."""
    bank_links = await database.run(lambda connection: bank_links_store.list_for_user(connection, user.id))
    report = await sync_bank_links(plaid, cipher, database, bank_links, live_balances=True)
    names = {bank_link.id: bank_link.institution_name for bank_link in bank_links}
    not_synced = [NotSynced(bank_link_id=link_id, institution_name=names[link_id], needs_login=code == LOGIN_REQUIRED) for link_id, code in report.failed]
    return Refreshed(total=report.total, not_synced=not_synced)


async def load_bank_logo(database: Database, user: User, bank_link_id: UUID) -> bytes | None:
    """The bank's logo as PNG bytes; None when it isn't theirs or Plaid gave it none."""
    logo = await database.run(lambda connection: bank_links_store.logo_for_user(connection, user.id, bank_link_id))
    return base64.b64decode(logo) if logo else None
