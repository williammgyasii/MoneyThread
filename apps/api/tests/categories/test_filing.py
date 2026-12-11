from dataclasses import replace
from uuid import UUID, uuid4

from moneythread.categories.filing import clashes_with, file_row, matches
from moneythread.categories.models import CategoryRule, Filing, RowToFile, RuleField, RuleMatch

WIRES, TRANSFERS, FAMILY, SUBSCRIPTIONS, OTHER = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
PLAID_MAP = {"TRANSFER_OUT_WIRE": WIRES, "TRANSFER_OUT": TRANSFERS, "OTHER": OTHER}

TAPTAP = RowToFile(
    id=uuid4(),
    name="PMNT SENT 1121 TAPTAP SEND",
    merchant_name="TapTap Send",
    category="TRANSFER_OUT",
    category_detailed="TRANSFER_OUT_WIRE",
    category_id=None,
    set_by=None,
)


def a_rule(value: str, category_id=FAMILY, *, field: RuleField = "description", match: RuleMatch = "contains") -> CategoryRule:
    return CategoryRule(id=uuid4(), field=field, match=match, value=value, category_id=category_id)


def file(row: RowToFile, *rules: CategoryRule, archived: frozenset[UUID] = frozenset()) -> Filing:
    return file_row(row, list(rules), PLAID_MAP, fallback=OTHER, archived=archived)


def test_when_no_rule_matches_then_plaids_detailed_code_files_the_row():
    assert file(TAPTAP) == Filing(category_id=WIRES, set_by="plaid", rule_clash=None)


def test_when_plaids_detailed_code_is_unknown_then_its_top_level_code_files_it():
    row = replace(TAPTAP, category_detailed="TRANSFER_OUT_SOMETHING_NEW")

    assert file(row).category_id == PLAID_MAP["TRANSFER_OUT"]


def test_when_plaid_gave_no_category_then_it_goes_to_the_fallback():
    row = replace(TAPTAP, category=None, category_detailed=None)

    assert file(row) == Filing(category_id=OTHER, set_by="plaid", rule_clash=None)


def test_when_a_rule_matches_then_it_beats_plaid():
    assert file(TAPTAP, a_rule("taptap")) == Filing(category_id=FAMILY, set_by="rule", rule_clash=None)


def test_when_two_rules_match_then_the_first_wins_and_the_clash_names_both():
    first, second = a_rule("TAPTAP", FAMILY), a_rule("PMNT SENT", SUBSCRIPTIONS)

    assert file(TAPTAP, first, second) == Filing(category_id=FAMILY, set_by="rule", rule_clash=(first.id, second.id))


def test_when_the_reader_picked_by_hand_then_no_rule_or_plaid_code_moves_it():
    picked = replace(TAPTAP, category_id=SUBSCRIPTIONS, set_by="you")

    assert file(picked, a_rule("taptap"), a_rule("PMNT")) == Filing(category_id=SUBSCRIPTIONS, set_by="you", rule_clash=None)


def test_when_a_row_was_filed_by_a_rule_that_is_gone_then_plaid_files_it_again():
    by_old_rule = replace(TAPTAP, category_id=FAMILY, set_by="rule")

    assert file(by_old_rule) == Filing(category_id=WIRES, set_by="plaid", rule_clash=None)


def test_when_plaids_detailed_code_points_at_an_archived_category_then_its_top_level_code_files_a_new_row():
    assert file(TAPTAP, archived=frozenset({WIRES})) == Filing(category_id=TRANSFERS, set_by="plaid", rule_clash=None)


def test_when_both_plaid_codes_point_at_archived_categories_then_a_new_row_goes_to_the_fallback():
    assert file(TAPTAP, archived=frozenset({WIRES, TRANSFERS})).category_id == OTHER


def test_when_a_row_is_already_in_the_archived_category_plaid_points_at_then_it_stays():
    already = replace(TAPTAP, category_id=WIRES, set_by="plaid")

    assert file(already, archived=frozenset({WIRES})) == Filing(category_id=WIRES, set_by="plaid", rule_clash=None)


def test_when_the_first_matching_rules_category_is_archived_then_the_next_rule_files_a_new_row_with_no_clash():
    archived_rule, next_rule = a_rule("TAPTAP", FAMILY), a_rule("PMNT SENT", SUBSCRIPTIONS)

    filed = file(TAPTAP, archived_rule, next_rule, archived=frozenset({FAMILY}))

    assert filed == Filing(category_id=SUBSCRIPTIONS, set_by="rule", rule_clash=None)


def test_when_the_only_matching_rules_category_is_archived_then_plaid_files_a_new_row():
    assert file(TAPTAP, a_rule("taptap"), archived=frozenset({FAMILY})) == Filing(category_id=WIRES, set_by="plaid", rule_clash=None)


def test_when_a_rule_filed_a_row_into_a_category_since_archived_then_the_row_stays():
    already = replace(TAPTAP, category_id=FAMILY, set_by="rule")

    assert file(already, a_rule("taptap"), archived=frozenset({FAMILY})) == Filing(category_id=FAMILY, set_by="rule", rule_clash=None)


def test_contains_on_the_description_ignores_case():
    assert matches(a_rule("taptap send"), TAPTAP)
    assert not matches(a_rule("remitly"), TAPTAP)


def test_is_on_the_merchant_needs_the_whole_name_ignoring_case_and_spaces_around():
    assert matches(a_rule(" taptap send ", field="merchant", match="is"), TAPTAP)
    assert not matches(a_rule("TapTap", field="merchant", match="is"), TAPTAP)


def test_a_merchant_rule_never_matches_a_row_with_no_merchant():
    assert not matches(a_rule("send", field="merchant"), replace(TAPTAP, merchant_name=None))


def test_clashes_name_each_rules_rivals_in_list_order_once():
    a, b, c, d = (uuid4() for _ in range(4))

    found = clashes_with([a, b, c, d], [(a, b), (c, a), (a, b)])

    assert found == {a: [b, c], b: [a], c: [a], d: []}
