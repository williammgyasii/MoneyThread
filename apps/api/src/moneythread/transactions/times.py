import datetime as dt


def bank_time(*, authorized_datetime: dt.datetime | None, datetime: dt.datetime | None) -> dt.datetime | None:
    """When the bank says it happened: the moment it was paid, else when it posted. Some banks send midnight UTC for
    "no time" (Plaid, /transactions/sync), so midnight on the dot counts as none."""
    for moment in (authorized_datetime, datetime):
        if moment is not None and moment.astimezone(dt.UTC).time() != dt.time(0, 0):
            return moment
    return None
