from collections import defaultdict
from uuid import UUID

from sqlalchemy import Connection, case, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from moneythread.payers.naming import match_name
from moneythread.planning.models import Mark, Payment
from moneythread.platform.tables import accounts, bank_links, recurring_marks, transactions
from moneythread.transactions.transactions_store import SHOWN, direction_of, in_mark, not_deleted

# A pending charge can post under an earlier date than the one he marked.
POSTS_EARLIER = 5


def save(connection: Connection, user_id: UUID, transaction_id: UUID, frequency: str, purpose: str | None) -> UUID | None:
    """Marks the name on one of his rows as recurring from that row's day. A name he already marked keeps its first
    day, unless he had stopped it: then it starts over here. None when the row isn't his or he deleted it."""
    row = connection.execute(
        select(
            match_name(transactions.c.merchant_name, transactions.c.name, transactions.c.payer_key).label("match_name"),
            direction_of(transactions.c.amount).label("direction"),
            transactions.c.date.label("started_on"),
            transactions.c.amount.label("started_amount"),
        )
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(transactions.c.id == transaction_id, bank_links.c.user_id == user_id, not_deleted())
    ).one_or_none()
    if row is None:
        return None
    statement = upsert(recurring_marks).values(user_id=user_id, frequency=frequency, purpose=purpose, **row._mapping)
    new, kept = statement.excluded, recurring_marks.c
    return connection.execute(
        statement.on_conflict_do_update(
            index_elements=[kept.user_id, kept.match_name, kept.direction],
            set_={
                "frequency": new.frequency,
                "purpose": new.purpose,
                "started_on": case((kept.stopped, new.started_on), else_=kept.started_on),
                "started_amount": case((kept.stopped, new.started_amount), else_=kept.started_amount),
                "stopped": False,
                "cancelled": False,
                "marked_at": func.now(),
            },
        ).returning(kept.id)
    ).scalar_one()


def set_stopped(connection: Connection, user_id: UUID, mark_id: UUID, stopped: bool, *, cancelled: bool) -> bool:
    """Stops one of his marks or brings it back; False when it isn't his."""
    statement = update(recurring_marks).where(recurring_marks.c.id == mark_id, recurring_marks.c.user_id == user_id)
    return connection.execute(statement.values(stopped=stopped, cancelled=cancelled)).rowcount == 1


def remove(connection: Connection, user_id: UUID, mark_id: UUID) -> bool:
    """Forgets one of his marks; False when it isn't his."""
    statement = delete(recurring_marks).where(recurring_marks.c.id == mark_id, recurring_marks.c.user_id == user_id)
    return connection.execute(statement).rowcount == 1


def list_with_payments(connection: Connection, user_id: UUID) -> list[tuple[Mark, list[Payment]]]:
    """Each of his marks with every payment that has its name, from the day it starts or just before."""
    fields = [recurring_marks.c[name] for name in Mark.__dataclass_fields__]
    marks = [Mark(**row._mapping) for row in connection.execute(select(*fields).where(recurring_marks.c.user_id == user_id))]
    if not marks:
        return []
    statement = (
        select(
            recurring_marks.c.id.label("mark_id"),
            transactions.c.id,
            transactions.c.date,
            transactions.c.amount,
            accounts.c.name.label("account_name"),
            transactions.c.name.label("description"),
            transactions.c.merchant_name,
            SHOWN.label("shown_name"),
            transactions.c.iso_currency_code,
            transactions.c.category,
            transactions.c.category_detailed,
            transactions.c.category_id,
        )
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .join(recurring_marks, recurring_marks.c.user_id == bank_links.c.user_id)
        .where(bank_links.c.user_id == user_id, in_mark(), transactions.c.date >= recurring_marks.c.started_on - POSTS_EARLIER, not_deleted())
        .order_by(transactions.c.date, transactions.c.id)
    )
    payments: dict[UUID, list[Payment]] = defaultdict(list)
    for row in connection.execute(statement):
        values = dict(row._mapping)
        payments[values.pop("mark_id")].append(Payment(**values))
    return [(mark, payments[mark.id]) for mark in marks]
