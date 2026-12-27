from sqlalchemy import ColumnElement, case, exists, func

from moneythread.platform.tables import payer_answers


def plain_name(merchant: ColumnElement[str | None], bank_text: ColumnElement[str]) -> ColumnElement[str]:
    """The merchant Plaid found, else the bank's own text."""
    return func.coalesce(func.nullif(func.trim(merchant), ""), bank_text)


def match_name(
    merchant: ColumnElement[str | None], bank_text: ColumnElement[str], payer_key: ColumnElement[str | None]
) -> ColumnElement[str]:
    """What tells one payer's rows and streams from another's: the merchant, else the cleaned payer, in lower case."""
    return func.lower(func.coalesce(func.nullif(func.trim(merchant), ""), payer_key, bank_text))


def shown_name(
    merchant: ColumnElement[str | None], bank_text: ColumnElement[str], payer_key: ColumnElement[str | None], user_id: ColumnElement
) -> ColumnElement[str]:
    """The name every page shows for a row or stream: the payer, when he said its names are the same payer; else the
    plain name."""
    said_same = exists().where(payer_answers.c.user_id == user_id, payer_answers.c.payer_key == payer_key, payer_answers.c.same.is_(True))
    return case((said_same, payer_key), else_=plain_name(merchant, bank_text))
