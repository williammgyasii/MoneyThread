"""Rows, Plaid pages and settings that tests in more than one area build."""

import base64
from datetime import date
from decimal import Decimal
import os
import uuid

from moneythread.accounts.ledger import load_ledger
from moneythread.banks import bank_links_store
from moneythread.banks.linking import link_bank
from moneythread.banks.models import AccountRecord, RecurringStreamRecord, SyncChanges, TransactionRecord
from moneythread.banks.plaid_client import SyncPage
from moneythread.config import Settings
from moneythread.platform.token_cipher import TokenCipher
from moneythread.transactions import transactions_store
from moneythread.transactions.models import TransactionQuery


def settings(*, bank_links_locked: bool) -> Settings:
    return Settings(
        plaid_client_id="client",
        plaid_secret="secret",
        plaid_environment="production",
        plaid_redirect_uri=None,
        token_key=None,
        access_team_domain=None,
        access_audience=None,
        dev_user_email="williammgyasii@gmail.com",
        bank_links_locked=bank_links_locked,
    )


def an_account(plaid_account_id: str, **overrides) -> AccountRecord:
    fields = {
        "plaid_account_id": plaid_account_id,
        "name": "Plaid Checking",
        "official_name": None,
        "mask": "0000",
        "type": "depository",
        "subtype": "checking",
        "current_balance": Decimal("110.00"),
        "available_balance": Decimal("100.00"),
        "iso_currency_code": "USD",
        **overrides,
    }
    return AccountRecord(**fields)


def a_transaction(plaid_transaction_id: str, plaid_account_id: str, **overrides) -> TransactionRecord:
    fields = {
        "plaid_transaction_id": plaid_transaction_id,
        "plaid_account_id": plaid_account_id,
        "date": date(2026, 11, 30),
        "authorized_date": None,
        "name": "Uber 063015 SF**POOL**",
        "merchant_name": "Uber",
        "amount": Decimal("-5.40"),
        "iso_currency_code": "USD",
        "category": "TRANSPORTATION",
        "category_detailed": "TRANSPORTATION_TAXIS_AND_RIDE_SHARES",
        "pending": False,
        **overrides,
    }
    return TransactionRecord(**fields)


def a_stream_record(plaid_stream_id: str, plaid_account_id: str, **overrides) -> RecurringStreamRecord:
    fields = {
        "plaid_stream_id": plaid_stream_id,
        "plaid_account_id": plaid_account_id,
        "direction": "inflow",
        "description": "PAYROLL ACME",
        "merchant_name": None,
        "frequency": "BIWEEKLY",
        "average_amount": Decimal("2500.00"),
        "last_amount": Decimal("2500.00"),
        "iso_currency_code": "USD",
        "first_date": date(2026, 1, 9),
        "last_date": date(2026, 12, 4),
        "predicted_next_date": date(2026, 12, 18),
        "is_active": True,
        "status": "MATURE",
        "category": "INCOME",
        "category_detailed": "INCOME_WAGES",
        **overrides,
    }
    return RecurringStreamRecord(**fields)


def changes(accounts=(), upserts=(), removed_ids=(), cursor="cursor-1") -> SyncChanges:
    return SyncChanges(
        accounts=list(accounts), upserts=list(upserts), removed_ids=list(removed_ids), next_cursor=cursor
    )


async def a_bank_link(database, user, suffix: str):
    return await database.run(
        lambda connection: bank_links_store.add(
            connection,
            user_id=user.id,
            plaid_item_id=f"item-{suffix}",
            institution_id="ins_109508",
            institution_name="First Platypus Bank",
            access_token_encrypted="sealed",
        )
    )


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def page(added=(), removed_ids=(), accounts=(), cursor="c1", status="HISTORICAL_UPDATE_COMPLETE"):
    return SyncPage(list(added), [], list(removed_ids), list(accounts), cursor, False, status)


def cipher() -> TokenCipher:
    return TokenCipher.from_base64(base64.b64encode(os.urandom(32)).decode())


def ids() -> tuple[str, str, str]:
    suffix = uuid.uuid4().hex[:8]
    return f"item-{suffix}", f"acct-{suffix}", f"txn-{suffix}"


async def ledger_of(database, user):
    return await load_ledger(database, user)


async def transactions_of(database, user):
    query = TransactionQuery(page_size=200)
    return await database.run(lambda connection: transactions_store.list_page(connection, user.id, query).transactions)


async def no_wait(_seconds: float) -> None:
    return None


async def link(plaid, token_cipher, database, user):
    return await link_bank(
        plaid,
        token_cipher,
        database,
        user,
        public_token="public-sandbox-1",
        institution_id="ins_109508",
        institution_name="First Platypus Bank",
        sleep=no_wait,
    )
