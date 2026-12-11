from moneythread.banks import bank_links_store
from moneythread.banks.ports import Cipher, Plaid
from moneythread.banks.syncing import SyncReport, sync_bank_links
from moneythread.platform.database import Database


async def sync_every_bank(plaid: Plaid, cipher: Cipher, database: Database) -> SyncReport:
    bank_links = await database.run(bank_links_store.list_all)
    return await sync_bank_links(plaid, cipher, database, bank_links, live_balances=False)
