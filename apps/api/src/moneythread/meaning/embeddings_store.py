"""What each row is embedded as. Its text is defined once, here, in SQL: a change by any writer (a sync, a note, a
category picked or renamed) shows up as a different md5, with no writer having to say so."""

from uuid import UUID

from sqlalchemy import Connection, and_, case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from moneythread.meaning.models import RowText
from moneythread.platform.tables import accounts, bank_links, categories, transaction_embeddings, transactions

_name = transactions.c.name
_merchant = func.nullif(func.trim(transactions.c.merchant_name), "")


# Built per query, not at import: the alias's name is random, and the Workers runtime refuses randomness at startup.
def _party():
    """The first counterparty that isn't just the bank name again: "Amazon" for "AMZN Mktp US*2K4"."""
    parties = func.jsonb_array_elements(
        case((func.jsonb_typeof(transactions.c.counterparties) == "array", transactions.c.counterparties), else_=func.jsonb_build_array())
    ).table_valued("value", with_ordinality="position").render_derived(name="party")
    party_name = func.nullif(func.trim(parties.c.value.op("->>")("name")), "")
    return (
        select(party_name)
        .select_from(parties)
        .where(party_name.is_not(None), func.lower(party_name) != func.lower(_name))
        .order_by(parties.c.position)
        .limit(1)
        .scalar_subquery()
    )


def _details():
    return func.concat_ws(
        "; ",
        case((func.lower(_merchant) != func.lower(_name), _merchant)),
        case((_merchant.is_(None), _party())),
        categories.c.name,
        case((func.nullif(func.trim(transactions.c.note), "").is_not(None), "note: " + transactions.c.note)),
    )


def _texts(user_id: UUID | None):
    """Each row's text, the reader's alone when `user_id` is given, with the md5 that says which text it is."""
    statement = (
        select(transactions.c.id, bank_links.c.user_id, _name.label("title"), _details().label("details"))
        .select_from(transactions)
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .join(bank_links, bank_links.c.id == accounts.c.bank_link_id)
        .outerjoin(categories, categories.c.id == transactions.c.category_id)
    )
    if user_id is not None:
        statement = statement.where(bank_links.c.user_id == user_id)
    texts = statement.subquery("texts")
    text_md5 = func.md5(case((texts.c.details == "", texts.c.title), else_=texts.c.title + "; " + texts.c.details))
    return select(texts, text_md5.label("text_md5")).subquery("hashed")


def stale_rows(connection: Connection, user_id: UUID | None, index_name: str, *, limit: int) -> list[RowText]:
    """Rows never embedded into `index_name`, or embedded with other text than they have now; every reader's when
    `user_id` is None."""
    rows, embedded = _texts(user_id), transaction_embeddings
    statement = (
        select(rows)
        .outerjoin(embedded, and_(embedded.c.transaction_id == rows.c.id, embedded.c.index_name == index_name))
        .where(or_(embedded.c.text_md5.is_(None), embedded.c.text_md5 != rows.c.text_md5))
        .order_by(rows.c.id)
        .limit(limit)
    )
    return [RowText(**row._mapping) for row in connection.execute(statement)]


def texts_of(connection: Connection, user_id: UUID, ids: list[UUID]) -> dict[UUID, RowText]:
    """The reader's rows among `ids`, as the models read them."""
    rows = _texts(user_id)
    return {row.id: RowText(**row._mapping) for row in connection.execute(select(rows).where(rows.c.id.in_(ids)))}


def left_behind(connection: Connection, index_name: str, *, limit: int) -> list[UUID]:
    """Rows embedded into `index_name` that are gone from Postgres: their vectors are still in the index."""
    embedded = transaction_embeddings
    gone = ~select(transactions.c.id).where(transactions.c.id == embedded.c.transaction_id).exists()
    statement = select(embedded.c.transaction_id).where(embedded.c.index_name == index_name, gone).limit(limit)
    return list(connection.execute(statement).scalars())


def forget(connection: Connection, ids: list[UUID], index_name: str) -> None:
    if ids:
        embedded = transaction_embeddings
        connection.execute(delete(embedded).where(embedded.c.index_name == index_name, embedded.c.transaction_id.in_(ids)))


def save_embedded(connection: Connection, rows: list[RowText], index_name: str) -> None:
    if not rows:
        return
    statement = insert(transaction_embeddings).values(
        [{"transaction_id": row.id, "index_name": index_name, "user_id": row.user_id, "text_md5": row.text_md5} for row in rows]
    )
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[transaction_embeddings.c.transaction_id, transaction_embeddings.c.index_name],
            set_={"text_md5": statement.excluded.text_md5, "embedded_at": func.now()},
        )
    )
