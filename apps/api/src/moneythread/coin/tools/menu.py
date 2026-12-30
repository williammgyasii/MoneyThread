"""The tools the model may pick from. Each only reads."""

from moneythread.coin.tools import budget, category_rows, category_totals, find_by_meaning, page_rows, recurring_bills
from moneythread.coin.tools.tool import Tool

TOOLS: tuple[Tool, ...] = (
    category_totals.TOOL,
    budget.TOOL,
    recurring_bills.TOOL,
    find_by_meaning.TOOL,
    category_rows.TOOL,
    page_rows.TOOL,
)
