from dataclasses import dataclass


@dataclass(frozen=True)
class Suggestion:
    """Money in whose bank texts clean to one payer but show under two or more names; he hasn't answered yet."""

    payer_key: str
    # Every name his rows show under today, in order.
    names: tuple[str, ...]


@dataclass(frozen=True)
class PayerAnswer:
    payer_key: str
    names: tuple[str, ...]
    # Yes: the rows show as the payer. No: they keep their own names.
    same: bool
