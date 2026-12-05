from decimal import Decimal

from moneythread.accounts import accounts_store
from moneythread.accounts.models import AccountView
from moneythread.home.models import NetWorth
from moneythread.platform.database import Database
from moneythread.platform.models import User

ZERO = Decimal("0.00")

# Plaid's account types; any other type still counts in net worth.
BUCKETS = {"depository": "cash", "investment": "investments", "credit": "credit_owed", "loan": "loans_owed"}


def summarize(accounts: list[AccountView]) -> NetWorth:
    """Adds balances up by Plaid account type; an account the bank gave no balance for is left out."""
    totals = dict.fromkeys(BUCKETS.values(), ZERO)
    net_worth = ZERO
    for account in accounts:
        if account.current_balance is None:
            continue
        net_worth += account.current_balance
        bucket = BUCKETS.get(account.type)
        if bucket is not None:
            totals[bucket] += account.current_balance
    times = [account.balance_as_of for account in accounts if account.balance_as_of is not None]
    return NetWorth(net_worth=net_worth, **totals, as_of=min(times, default=None))


async def load_dashboard(database: Database, user: User) -> NetWorth:
    accounts = await database.run(lambda connection: accounts_store.list_accounts(connection, user.id))
    return summarize(accounts)
