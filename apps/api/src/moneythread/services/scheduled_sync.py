from moneythread.adapters import bank_links_store
from moneythread.adapters.database import Database
from moneythread.services.ports import Cipher, Plaid
from moneythread.services.syncing import SyncReport, sync_bank_links


async def sync_every_bank(plaid: Plaid, cipher: Cipher, database: Database) -> SyncReport:
    bank_links = await database.run(bank_links_store.list_all)
    return await sync_bank_links(plaid, cipher, database, bank_links)
