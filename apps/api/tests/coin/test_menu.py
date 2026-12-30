import datetime as dt
import re

import pytest

from moneythread.coin.tools.menu import TOOLS
from moneythread.coin.tools.tool import BadInput, month_of, schema


def test_each_tool_on_the_menu_is_described_to_the_model_as_a_function_with_its_inputs():
    for tool in TOOLS:
        described = schema(tool)

        assert described["type"] == "function"
        assert described["function"]["name"] == tool.name
        assert len(described["function"]["description"]) > 20
        assert described["function"]["parameters"]["type"] == "object"
        assert set(described["function"]["parameters"]["required"]) <= set(described["function"]["parameters"]["properties"])


def test_the_menu_names_each_tool_once():
    names = [tool.name for tool in TOOLS]

    assert names == ["category_totals", "budget", "recurring_bills", "find_by_meaning", "category_rows", "page_rows"]


def test_when_a_month_is_given_as_the_model_writes_it_then_it_reads_as_its_first_day():
    assert month_of({"month": "2026-11"}) == dt.date(2026, 11, 1)


def test_when_a_tool_takes_a_month_then_its_description_names_none_the_model_could_copy():
    """An example month (2026-11) was read as the month to use when he named none."""
    for tool in TOOLS:
        assert not re.search(r"\d{4}-\d{2}", str(tool.inputs)), tool.name


@pytest.mark.parametrize("arguments", [{}, {"month": "November"}, {"month": "2026-13"}, {"month": 202611}])
def test_when_a_month_is_missing_or_not_a_month_then_the_input_is_bad(arguments):
    with pytest.raises(BadInput):
        month_of(arguments)
