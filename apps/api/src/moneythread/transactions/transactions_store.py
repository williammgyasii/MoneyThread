import datetime as dt
from dataclasses import replace
from uuid import UUID

from sqlalchemy import ColumnElement, Connection, Date, Row, Select, Subquery, and_, bindparam, case, cast, exists, func, literal_column, not_, or_, select, tuple_, update

from moneythread.categories.models import Filing, RowToFile
from moneythread.payers.naming import match_name, shown_name
from moneythread.platform.tables import accounts, bank_links, categories, recurring_marks, recurring_stream_transactions, transactions
from moneythread.transactions.models import (
    OWN_TRANSFERS,
    CategoryCount,
    CategoryTotal,
    DayMoney,
    DayTotal,
    Direction,
    FiledCategory,
    FilterAccount,
    MerchantTotal,
    MonthTotal,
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

SHOWN = shown_name(transactions.c.merchant_name, transactions.c.name, transactions.c.payer_key, bank_links.c.user_id)
SHOWN_NAME = func.lower(SHOWN)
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
    views = [_view({k: v for k, v in row._mapping.items() if k != "sort_value"}) for row in shown]
    return TransactionsPage(transactions=views, total=total, next_cursor=next_cursor)


def list_by_ids(connection: Connection, user_id: UUID, query: TransactionQuery, ids: list[UUID]) -> list[TransactionView]:
    """The user's rows among `ids` that are inside `query`'s filters but that its search's letters didn't find, in the
    order of `ids`."""
    if not ids:
        return []
    balances = _balances_after(user_id)
    conditions = [*_matching(user_id, replace(query, search=None)), transactions.c.id.in_(ids)]
    if query.search:
        conditions.append(not_(func.coalesce(_letters_match(query.search), False)))
    statement = _joined(select(*_view_columns(balances))).outerjoin(balances, balances.c.id == transactions.c.id).where(*conditions)
    found = {view.id: view for view in (_view(dict(row._mapping)) for row in connection.execute(statement))}
    return [found[row_id] for row_id in ids if row_id in found]


def get_detail(connection: Connection, user_id: UUID, transaction_id: UUID) -> TransactionDetail | None:
    """The user's row with this id and everything kept about it; None when it isn't theirs."""
    balances = _balances_after(user_id)
    statement = select(
        *_view_columns(balances),
        accounts.c.type.label("account_type"),
        accounts.c.subtype.label("account_subtype"),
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
    shown = [*FILED_FIELDS, *(field for field in TransactionView.__dataclass_fields__ if field not in ("counterpart", "filed"))]
    view = _view({column: values.pop(column) for column in shown})
    return TransactionDetail(row=view, **values)


def list_rows_to_file(connection: Connection, user_id: UUID) -> list[RowToFile]:
    """Every row of the user's that filing may move: all but the ones they filed themselves."""
    statement = _joined(
        select(
            transactions.c.id,
            transactions.c.name,
            transactions.c.merchant_name,
            transactions.c.category,
            transactions.c.category_detailed,
            transactions.c.category_id,
            transactions.c.category_set_by.label("set_by"),
            transactions.c.rule_clash,
        )
    ).where(
        bank_links.c.user_id == user_id,
        or_(transactions.c.category_set_by.is_distinct_from("you"), transactions.c.category_id.is_(None)),
    )
    return [RowToFile(**{**row._mapping, "rule_clash": _ids(row.rule_clash)}) for row in connection.execute(statement)]


def clash_sets(connection: Connection, user_id: UUID) -> list[tuple[UUID, ...]]:
    """Each distinct set of rules that matched one of the reader's rows together."""
    statement = (
        select(transactions.c.rule_clash)
        .distinct()
        .join(accounts, accounts.c.id == transactions.c.account_id)
        .join(bank_links, bank_links.c.id == accounts.c.bank_link_id)
        .where(bank_links.c.user_id == user_id, transactions.c.rule_clash.is_not(None), not_deleted())
    )
    return [tuple(clash) for clash in connection.execute(statement).scalars()]


def save_filings(connection: Connection, filings: dict[UUID, Filing]) -> None:
    """Leaves `updated_at` alone: that says when Plaid last changed the row."""
    if not filings:
        return
    statement = (
        update(transactions)
        .where(transactions.c.id == bindparam("row_id"))
        .values(
            category_id=bindparam("filed_in"),
            category_set_by=bindparam("filed_by"),
            rule_clash=bindparam("clash"),
        )
    )
    # In id order, so two refiles of the same rows take their locks in the same order.
    connection.execute(
        statement,
        [
            {
                "row_id": row_id,
                "filed_in": filing.category_id,
                "filed_by": filing.set_by,
                "clash": None if filing.rule_clash is None else list(filing.rule_clash),
            }
            for row_id, filing in sorted(filings.items())
        ],
    )


def pick_category(connection: Connection, user_id: UUID, transaction_id: UUID, category_id: UUID | None) -> bool:
    """The reader files the row themselves; None hands it back to their rules and Plaid. False when it isn't theirs."""
    theirs = _joined(select(transactions.c.id)).where(bank_links.c.user_id == user_id, transactions.c.id == transaction_id)
    statement = (
        update(transactions)
        .where(transactions.c.id.in_(theirs.scalar_subquery()))
        .values(category_id=category_id, category_set_by=None if category_id is None else "you", rule_clash=None)
    )
    return connection.execute(statement).rowcount == 1


def save_note(connection: Connection, user_id: UUID, transaction_id: UUID, note: str | None) -> bool:
    """His note on one of his rows, replacing any earlier one; None takes it off. False when the row isn't his."""
    theirs = _joined(select(transactions.c.id)).where(bank_links.c.user_id == user_id, transactions.c.id == transaction_id)
    statement = update(transactions).where(transactions.c.id.in_(theirs.scalar_subquery())).values(note=note)
    return connection.execute(statement).rowcount == 1


def save_deleted(connection: Connection, user_id: UUID, transaction_id: UUID, deleted: bool) -> bool:
    """Deletes one of his rows, keeping when he first did, or restores it. False when the row isn't his."""
    theirs = _joined(select(transactions.c.id)).where(bank_links.c.user_id == user_id, transactions.c.id == transaction_id)
    deleted_at = func.coalesce(transactions.c.deleted_at, func.now()) if deleted else None
    statement = update(transactions).where(transactions.c.id.in_(theirs.scalar_subquery())).values(deleted_at=deleted_at)
    return connection.execute(statement).rowcount == 1


FILED_FIELDS = {f"filed_{field}": field for field in FiledCategory.__dataclass_fields__}


def _view(values: dict) -> TransactionView:
    filed = {field: values.pop(column) for column, field in FILED_FIELDS.items()}
    category = None if filed["id"] is None else FiledCategory(**filed)
    return TransactionView(**{**values, "filed": category, "rule_clash": _ids(values["rule_clash"])})


def _ids(stored: list[UUID] | None) -> tuple[UUID, ...] | None:
    return None if stored is None else tuple(stored)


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
        SHOWN.label("shown_name"),
        transactions.c.amount,
        transactions.c.iso_currency_code,
        transactions.c.category,
        transactions.c.category_detailed,
        transactions.c.pending,
        transactions.c.logo_url,
        transactions.c.payment_channel,
        balances.c.balance_after,
        transactions.c.first_seen_at,
        transactions.c.datetime,
        transactions.c.authorized_datetime,
        categories.c.id.label("filed_id"),
        categories.c.name.label("filed_name"),
        categories.c.type.label("filed_type"),
        categories.c.color.label("filed_color"),
        categories.c.icon.label("filed_icon"),
        transactions.c.category_set_by,
        transactions.c.rule_clash,
        transactions.c.note,
        transactions.c.deleted_at.is_not(None).label("deleted"),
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
            out_t.c.deleted_at.is_(None),
            into_t.c.deleted_at.is_(None),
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
    return (
        statement.select_from(transactions)
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .outerjoin(categories, transactions.c.category_id == categories.c.id)
    )


def _matching(user_id: UUID, query: TransactionQuery) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [bank_links.c.user_id == user_id]
    if query.search:
        conditions.append(_letters_match(query.search))
    if query.account_ids:
        conditions.append(transactions.c.account_id.in_(query.account_ids))
    if query.category_ids:
        conditions.append(transactions.c.category_id.in_(query.category_ids))
    if query.direction is Direction.IN:
        conditions.append(transactions.c.amount > 0)
    if query.direction is Direction.OUT:
        conditions.append(transactions.c.amount < 0)
    if query.pending is not None:
        conditions.append(transactions.c.pending.is_(query.pending))
    conditions.extend(_in_months(query.months))
    if query.week is not None:
        conditions.append(transactions.c.date.between(query.week.start, query.week.end))
    if query.hide_own_transfers:
        conditions.append(not_own_transfer())
    conditions.append(transactions.c.deleted_at.is_not(None) if query.deleted else not_deleted())
    if query.stream_id is not None:
        in_stream = select(recurring_stream_transactions.c.plaid_transaction_id).where(recurring_stream_transactions.c.stream_id == query.stream_id)
        his_mark = exists().where(recurring_marks.c.id == query.stream_id, recurring_marks.c.user_id == user_id, in_mark())
        conditions.append(or_(transactions.c.plaid_transaction_id.in_(in_stream), his_mark))
    return conditions


def _letters_match(search: str) -> ColumnElement[bool]:
    """The search box's own test: the words appear in the bank's name, the merchant, the name it shows under (a payer
    he named) or his note. Null, not false, for a row whose merchant and note are both empty."""
    return or_(
        transactions.c.name.icontains(search, autoescape=True),
        SHOWN.icontains(search, autoescape=True),
        transactions.c.merchant_name.icontains(search, autoescape=True),
        transactions.c.note.icontains(search, autoescape=True),
    )


def direction_of(amount: ColumnElement) -> ColumnElement[str]:
    """Plaid's words for money in and money out."""
    return case((amount > 0, "inflow"), else_="outflow")


def in_mark() -> ColumnElement[bool]:
    """The row has the name and direction of a payment he marked as recurring."""
    return and_(
        recurring_marks.c.match_name == match_name(transactions.c.merchant_name, transactions.c.name, transactions.c.payer_key),
        recurring_marks.c.direction == direction_of(transactions.c.amount),
    )


def not_deleted() -> ColumnElement[bool]:
    """Rows he hasn't deleted: the only ones any list or total counts. Balances count every row, deleted or not."""
    return transactions.c.deleted_at.is_(None)


def not_own_transfer() -> ColumnElement[bool]:
    """Not a move between his own accounts, by the category he files it in; needs `categories` outer-joined.
    A row not filed yet (between a sync and its refile) falls back to Plaid's own-transfer codes."""
    detailed = transactions.c.category_detailed
    not_plaids_transfer = or_(transactions.c.category_id.is_not(None), detailed.is_(None), detailed.not_in(OWN_TRANSFERS))
    return and_(categories.c.type.is_distinct_from("transfer"), not_plaids_transfer)


def list_facets(connection: Connection, user_id: UUID, months: tuple[dt.date, ...]) -> TransactionFacets:
    """Every account, and each category with how many rows it holds in `months` (none: every month)."""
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
        _joined(select(transactions.c.category_id, uses))
        .where(bank_links.c.user_id == user_id, transactions.c.category_id.is_not(None), not_deleted(), *_in_months(months))
        .group_by(transactions.c.category_id)
        .order_by(uses.desc(), transactions.c.category_id)
    )
    return TransactionFacets(
        accounts=[FilterAccount(**row._mapping) for row in account_rows],
        categories=[CategoryCount(row.category_id, row.uses) for row in category_rows],
    )


def totals_by_category(connection: Connection, user_id: UUID, months: tuple[dt.date, ...]) -> list[CategoryTotal]:
    """Settled rows per category they are filed in, in the months starting on `months` (every row when empty),
    biggest first. A pending charge can still change or vanish, so it doesn't count yet."""
    total = func.sum(transactions.c.amount)
    statement = (
        _joined(select(categories.c.id, categories.c.type, total, func.count()))
        .where(bank_links.c.user_id == user_id, transactions.c.pending.is_(False), not_deleted(), categories.c.id.is_not(None), *_in_months(months))
        .group_by(categories.c.id, categories.c.type)
        .order_by(func.abs(total).desc(), categories.c.position)
    )
    return [CategoryTotal(category_id=row[0], type=row[1], total=row[2], count=row[3]) for row in connection.execute(statement)]


def category_by_month(connection: Connection, user_id: UUID, category_id: UUID, months: tuple[dt.date, ...]) -> list[MonthTotal]:
    """One category's settled rows per month, in the months starting on `months` (every month when empty), oldest first."""
    # A literal, not a parameter: Postgres must see the same expression in SELECT and GROUP BY.
    month = cast(func.date_trunc(literal_column("'month'"), transactions.c.date), Date)
    statement = (
        _joined(select(month, func.sum(transactions.c.amount), func.count()))
        .where(*_settled_in(user_id, category_id, months))
        .group_by(month)
        .order_by(month)
    )
    return [MonthTotal(month=row[0], total=row[1], count=row[2]) for row in connection.execute(statement)]


def category_by_day(connection: Connection, user_id: UUID, category_id: UUID, month: dt.date) -> list[DayTotal]:
    """One category's settled rows per day of the month starting on `month`, oldest first; days with none left out."""
    statement = (
        _joined(select(transactions.c.date, func.sum(transactions.c.amount), func.count()))
        .where(*_settled_in(user_id, category_id, (month,)))
        .group_by(transactions.c.date)
        .order_by(transactions.c.date)
    )
    return [DayTotal(day=row[0], total=row[1], count=row[2]) for row in connection.execute(statement)]


def money_by_day(connection: Connection, user_id: UUID, query: TransactionQuery) -> list[DayMoney]:
    """The rows `query`'s filters keep, per day, money in and money out apart; days with none left out."""
    amount = transactions.c.amount
    zero = literal_column("0")
    statement = (
        _joined(
            select(
                transactions.c.date,
                func.coalesce(func.sum(amount).filter(amount > 0), zero),
                func.coalesce(func.sum(amount).filter(amount < 0), zero),
                func.count(),
            )
        )
        .where(*_matching(user_id, query))
        .group_by(transactions.c.date)
        .order_by(transactions.c.date)
    )
    return [DayMoney(day=row[0], money_in=row[1], money_out=row[2], count=row[3]) for row in connection.execute(statement)]


def top_merchants(connection: Connection, user_id: UUID, category_id: UUID, months: tuple[dt.date, ...], *, keep: int) -> list[MerchantTotal]:
    """The `keep` merchants a category's settled rows add up to most, as the table names a row; the same name in
    another case is the same merchant."""
    # Named first, then grouped: Postgres can't group by the name itself, since it looks up his answers.
    named = _joined(select(SHOWN.label("name"), transactions.c.amount)).where(*_settled_in(user_id, category_id, months)).subquery()
    total = func.sum(named.c.amount)
    statement = (
        select(func.max(named.c.name), total, func.count())
        .group_by(func.lower(named.c.name))
        .order_by(func.abs(total).desc(), func.lower(named.c.name))
        .limit(keep)
    )
    return [MerchantTotal(name=row[0], total=row[1], count=row[2]) for row in connection.execute(statement)]


def _settled_in(user_id: UUID, category_id: UUID, months: tuple[dt.date, ...]) -> list[ColumnElement[bool]]:
    return [
        bank_links.c.user_id == user_id,
        transactions.c.category_id == category_id,
        transactions.c.pending.is_(False),
        not_deleted(),
        *_in_months(months),
    ]


def _in_months(months: tuple[dt.date, ...]) -> list[ColumnElement[bool]]:
    """Rows dated in any of the months starting on `months`; no condition when there are none."""
    if not months:
        return []
    return [or_(*(and_(transactions.c.date >= month, transactions.c.date < _month_after(month)) for month in months))]


def _month_after(month: dt.date) -> dt.date:
    return dt.date(month.year + month.month // 12, month.month % 12 + 1, 1)
