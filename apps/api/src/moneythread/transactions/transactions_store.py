from uuid import UUID

from sqlalchemy import ColumnElement, Connection, Row, Select, Subquery, and_, func, or_, select, tuple_

from moneythread.platform.tables import accounts, bank_links, transactions
from moneythread.transactions.models import (
    OWN_TRANSFERS,
    CategoryCount,
    Direction,
    FilterAccount,
    TransactionCursor,
    TransactionDetail,
    TransactionFacets,
    TransactionQuery,
    TransactionSort,
    TransactionsPage,
    TransactionView,
    TransferCandidate,
    TransferSide,
)

SHOWN_NAME = func.lower(func.coalesce(transactions.c.merchant_name, transactions.c.name))
# Accounts whose balance moves with each transaction; an investment's moves with the market, a loan's with interest.
BALANCED_ACCOUNT_TYPES = ("depository", "credit")


def list_page(connection: Connection, user_id: UUID, query: TransactionQuery) -> TransactionsPage:
    """One page in `query`'s order, from after its cursor; keyset paging, so rows a sync adds meanwhile cause no repeats."""
    key = _sort_key(query.sort)
    matching = _matching(user_id, query)
    balances = _balances_after(user_id)
    page = select(*_view_columns(balances), key.label("sort_value"))
    page = _joined(page).outerjoin(balances, balances.c.id == transactions.c.id).where(*matching)
    if query.after is not None:
        position = tuple_(key, transactions.c.id)
        after = tuple_(query.after.value, query.after.id)
        page = page.where(position < after if query.descending else position > after)
    order = [key.desc(), transactions.c.id.desc()] if query.descending else [key.asc(), transactions.c.id.asc()]
    # One row past the page says whether there is a next one.
    rows = list(connection.execute(page.order_by(*order).limit(query.page_size + 1)))
    total = connection.execute(_joined(select(func.count())).where(*matching)).scalar_one()

    shown = rows[: query.page_size]
    next_cursor = None
    if len(rows) > query.page_size:
        last = shown[-1]
        next_cursor = TransactionCursor(query.sort, query.descending, last.sort_value, last.id)
    views = [TransactionView(**{k: v for k, v in row._mapping.items() if k != "sort_value"}) for row in shown]
    return TransactionsPage(transactions=views, total=total, next_cursor=next_cursor)


def get_detail(connection: Connection, user_id: UUID, transaction_id: UUID) -> TransactionDetail | None:
    """The user's row with this id and everything kept about it; None when it isn't theirs."""
    balances = _balances_after(user_id)
    statement = select(
        *_view_columns(balances),
        accounts.c.type.label("account_type"),
        accounts.c.subtype.label("account_subtype"),
        transactions.c.datetime,
        transactions.c.authorized_datetime,
        transactions.c.website,
        transactions.c.category_confidence,
        transactions.c.original_description,
        transactions.c.location,
        transactions.c.payment_meta,
        transactions.c.counterparties,
        transactions.c.updated_at.label("changed_at"),
    )
    row = connection.execute(
        _joined(statement)
        .outerjoin(balances, balances.c.id == transactions.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.id == transaction_id)
    ).one_or_none()
    if row is None:
        return None
    values = dict(row._mapping)
    view = TransactionView(**{field: values.pop(field) for field in TransactionView.__dataclass_fields__ if field != "counterpart"})
    return TransactionDetail(row=view, **values)


def _view_columns(balances: Subquery) -> list[ColumnElement]:
    """What the table shows of a row; `balances` from `_balances_after`, joined by id."""
    return [
        transactions.c.id,
        transactions.c.account_id,
        accounts.c.name.label("account_name"),
        accounts.c.mask.label("account_mask"),
        bank_links.c.id.label("bank_link_id"),
        bank_links.c.institution_name,
        bank_links.c.logo.is_not(None).label("bank_has_logo"),
        bank_links.c.primary_color.label("bank_primary_color"),
        transactions.c.date,
        transactions.c.authorized_date,
        transactions.c.name,
        transactions.c.merchant_name,
        transactions.c.amount,
        transactions.c.iso_currency_code,
        transactions.c.category,
        transactions.c.category_detailed,
        transactions.c.pending,
        transactions.c.logo_url,
        transactions.c.payment_channel,
        balances.c.balance_after,
        transactions.c.first_seen_at,
    ]


def list_transfer_candidates(connection: Connection, user_id: UUID, within_days: int) -> list[TransferCandidate]:
    """Every settled pair that could be one move between the user's accounts: money out of one, the same amount into
    another within `within_days`, and at least one side filed as an own transfer. Over all their rows, before any search
    or page, so a row's other side is found even when it isn't shown."""
    out_t, into_t = transactions.alias("out_t"), transactions.alias("into_t")
    out_a, into_a = accounts.alias("out_a"), accounts.alias("into_a")
    out_b, into_b = bank_links.alias("out_b"), bank_links.alias("into_b")
    statement = (
        select(
            out_t.c.id.label("out_id"),
            out_t.c.account_id.label("out_account_id"),
            out_a.c.name.label("out_account_name"),
            out_a.c.mask.label("out_account_mask"),
            out_t.c.date.label("out_date"),
            into_t.c.id.label("into_id"),
            into_t.c.account_id.label("into_account_id"),
            into_a.c.name.label("into_account_name"),
            into_a.c.mask.label("into_account_mask"),
            into_t.c.date.label("into_date"),
        )
        .select_from(out_t)
        .join(out_a, out_t.c.account_id == out_a.c.id)
        .join(out_b, out_a.c.bank_link_id == out_b.c.id)
        .join(
            into_t,
            and_(
                into_t.c.amount == -out_t.c.amount,
                into_t.c.account_id != out_t.c.account_id,
                (into_t.c.date - out_t.c.date).between(-within_days, within_days),
            ),
        )
        .join(into_a, into_t.c.account_id == into_a.c.id)
        .join(into_b, into_a.c.bank_link_id == into_b.c.id)
        .where(
            out_b.c.user_id == user_id,
            into_b.c.user_id == user_id,
            out_t.c.amount < 0,
            out_t.c.pending.is_(False),
            into_t.c.pending.is_(False),
            or_(out_t.c.category_detailed.in_(OWN_TRANSFERS), into_t.c.category_detailed.in_(OWN_TRANSFERS)),
        )
    )
    return [TransferCandidate(out=_side(row, "out"), into=_side(row, "into")) for row in connection.execute(statement)]


def _side(row: Row, prefix: str) -> TransferSide:
    values = row._mapping
    return TransferSide(
        id=values[f"{prefix}_id"],
        account_id=values[f"{prefix}_account_id"],
        account_name=values[f"{prefix}_account_name"],
        account_mask=values[f"{prefix}_account_mask"],
        date=values[f"{prefix}_date"],
    )


def _balances_after(user_id: UUID) -> Subquery:
    """Each settled row's balance just after it: today's balance, less every settled row that came later.

    Over all the user's rows, before any search or page, so rows hidden from the page still count.
    Pending rows have none: Plaid's current balance doesn't hold them yet.
    """
    newest_first = (transactions.c.date.desc(), transactions.c.datetime.desc().nulls_last(), transactions.c.id.desc())
    later = func.sum(transactions.c.amount).over(partition_by=transactions.c.account_id, order_by=newest_first, rows=(None, -1))
    statement = select(transactions.c.id, (accounts.c.current_balance - func.coalesce(later, 0)).label("balance_after"))
    return (
        _joined(statement)
        .where(
            bank_links.c.user_id == user_id,
            accounts.c.type.in_(BALANCED_ACCOUNT_TYPES),
            transactions.c.pending.is_(False),
        )
        .subquery()
    )


def _sort_key(sort: TransactionSort) -> ColumnElement:
    return {
        TransactionSort.DATE: transactions.c.date,
        TransactionSort.AMOUNT: transactions.c.amount,
        TransactionSort.NAME: SHOWN_NAME,
    }[sort]


def _joined(statement: Select) -> Select:
    return statement.select_from(transactions).join(accounts, transactions.c.account_id == accounts.c.id).join(
        bank_links, accounts.c.bank_link_id == bank_links.c.id
    )


def _matching(user_id: UUID, query: TransactionQuery) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [bank_links.c.user_id == user_id]
    if query.search:
        conditions.append(
            or_(
                transactions.c.name.icontains(query.search, autoescape=True),
                transactions.c.merchant_name.icontains(query.search, autoescape=True),
            )
        )
    if query.account_ids:
        conditions.append(transactions.c.account_id.in_(query.account_ids))
    if query.categories:
        conditions.append(transactions.c.category.in_(query.categories))
    if query.direction is Direction.IN:
        conditions.append(transactions.c.amount > 0)
    if query.direction is Direction.OUT:
        conditions.append(transactions.c.amount < 0)
    if query.pending is not None:
        conditions.append(transactions.c.pending.is_(query.pending))
    if query.since is not None:
        conditions.append(transactions.c.date >= query.since)
    if query.until is not None:
        conditions.append(transactions.c.date <= query.until)
    if query.hide_own_transfers:
        detailed = transactions.c.category_detailed
        conditions.append(or_(detailed.is_(None), detailed.not_in(OWN_TRANSFERS)))
    return conditions


def list_facets(connection: Connection, user_id: UUID) -> TransactionFacets:
    account_rows = connection.execute(
        select(
            accounts.c.id,
            accounts.c.name,
            accounts.c.mask,
            bank_links.c.id.label("bank_link_id"),
            bank_links.c.institution_name,
            bank_links.c.logo.is_not(None).label("bank_has_logo"),
            bank_links.c.primary_color.label("bank_primary_color"),
        )
        .select_from(accounts)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id)
        .order_by(bank_links.c.institution_name, accounts.c.name)
    )
    # Not "count": a row is a tuple, and tuples already have a count().
    uses = func.count().label("uses")
    category_rows = connection.execute(
        _joined(select(transactions.c.category, uses))
        .where(bank_links.c.user_id == user_id, transactions.c.category.is_not(None))
        .group_by(transactions.c.category)
        .order_by(uses.desc(), transactions.c.category)
    )
    return TransactionFacets(
        accounts=[FilterAccount(**row._mapping) for row in account_rows],
        categories=[CategoryCount(row.category, row.uses) for row in category_rows],
    )
