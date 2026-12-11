"""Which category a row goes in: the reader's own pick, then their rules in order, then Plaid's code."""

from uuid import UUID

from moneythread.categories.models import CategoryRule, Filing, RowToFile


def matches(rule: CategoryRule, row: RowToFile) -> bool:
    text = row.name if rule.field == "description" else row.merchant_name
    if text is None:
        return False
    wanted, seen = rule.value.strip().casefold(), text.strip().casefold()
    return wanted in seen if rule.match == "contains" else wanted == seen


def file_row(
    row: RowToFile, rules: list[CategoryRule], plaid_map: dict[str, UUID], *, fallback: UUID, archived: frozenset[UUID]
) -> Filing:
    """`rules` in the reader's order; `plaid_map` from each Plaid code to the category it points to.

    An archived category takes no new rows: a rule or code pointing at it is passed over, unless the row is in it already.
    """
    if row.set_by == "you" and row.category_id is not None:
        return Filing(category_id=row.category_id, set_by="you", rule_clash=None)

    def open_to(category_id: UUID) -> bool:
        return category_id not in archived or category_id == row.category_id

    matched = [rule for rule in rules if open_to(rule.category_id) and matches(rule, row)]
    if matched:
        clash = tuple(rule.id for rule in matched) if len(matched) > 1 else None
        return Filing(category_id=matched[0].category_id, set_by="rule", rule_clash=clash)
    for code in (row.category_detailed, row.category):
        if code is not None and code in plaid_map and open_to(plaid_map[code]):
            return Filing(category_id=plaid_map[code], set_by="plaid", rule_clash=None)
    return Filing(category_id=fallback, set_by="plaid", rule_clash=None)


def clashes_with(rule_ids: list[UUID], clash_sets: list[tuple[UUID, ...]]) -> dict[UUID, list[UUID]]:
    """For each rule, the others that matched a row alongside it, in the reader's order."""
    rivals: dict[UUID, set[UUID]] = {rule_id: set() for rule_id in rule_ids}
    for clash in clash_sets:
        for rule_id in clash:
            rivals.setdefault(rule_id, set()).update(other for other in clash if other != rule_id)
    return {rule_id: [other for other in rule_ids if other in rivals[rule_id]] for rule_id in rule_ids}
