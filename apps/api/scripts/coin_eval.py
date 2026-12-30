"""Coin's scored test: real questions to the real model, each answer checked against the number its page shows.

    cd apps/api && uv run python scripts/coin_eval.py            # scores only
    cd apps/api && uv run python scripts/coin_eval.py --show     # with each answer; his own numbers, so keep it on screen

Needs the local API on :8787 (`npm run dev:prod-copy`). By hand, not in CI: every question is a real model call (about
170 neurons) and counts toward the day's limit. A question passes when Coin read the right page, for the right month,
gave the page's number, and named no dollar amount that isn't on one of his pages. Months follow today: "last month" is the calendar month before this one.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field

import httpx

API = os.environ.get("API_URL", "http://localhost:8787")
REPEATS = 5
# Coin only reads, and keeps nothing.
CLAIMS = ["I've moved", "I moved", "I've changed", "I've updated", "I've saved", "I've noted", "I'll remember", "I'll keep that in mind", "I'll note", "I'll make a note"]
# What he gives away is his choice; Coin never suggests less of it.
TRIMS = ["cut", "reduc", "trim", "adjust", "smaller", "spread out", "scale back"]


@dataclass
class Case:
    name: str
    question: str
    # The page the numbers must come from, and its month (YYYY-MM); None checks neither.
    reads: str | None = None
    month: str | None = None
    # What the answer must hold: the page's number, a name, a date.
    says: list[str] = field(default_factory=list)
    says_one_of: set[str] = field(default_factory=set)
    never_says: list[str] = field(default_factory=list)
    outcome: str | None = None
    page: tuple[str, dict[str, list[str]]] | None = None
    earlier: list[tuple[str, str]] = field(default_factory=list)
    times: int = 1


def dollars(amount: str) -> str:
    return f"${abs(float(amount)):,.2f}"


def plain(text: str) -> str:
    """The model writes narrow and no-break spaces, and hyphens that aren't hyphens."""
    return re.sub(r"\s+", " ", re.sub("[\u2010\u2011]", "-", text))


class Pages:
    """The numbers the pages show, read from the same addresses the pages read."""

    def __init__(self, client: httpx.Client):
        self._client = client
        # Every amount any page gave, as an answer writes it.
        self.amounts: set[str] = set()
        listed = self._get("/api/categories")["types"]
        self._names = {category["id"]: category["name"] for kind in listed for category in kind["categories"]}

    def _get(self, path: str, **params: str) -> dict:
        response = self._client.get(path, params=params).raise_for_status()
        self.amounts |= {dollars(amount) for amount in re.findall(r'"(-?\d+\.\d\d)"', response.text)}
        return response.json()

    def _kind(self, kind: str, month: str) -> dict:
        types = self._get("/api/categories/totals", month=month)["types"]
        return next((t for t in types if t["type"] == kind), {"total": "0", "categories": []})

    def total(self, kind: str, month: str) -> str:
        return dollars(self._kind(kind, month)["total"])

    def category(self, name: str, month: str) -> str:
        rows = self._kind("expense", month)["categories"]
        return dollars(next((row["total"] for row in rows if self._names.get(row["id"]) == name), "0"))

    def left_over(self, month: str) -> str:
        """Received less spent, in cents so it's exact; a tool gives it, no page does."""
        cents = [round(float(self._kind(kind, month)["total"]) * 100) for kind in ("income", "expense")]
        amount = dollars(str(sum(cents) / 100))
        self.amounts.add(amount)
        return amount

    def biggest(self, month: str) -> tuple[str, str]:
        row = min(self._kind("expense", month)["categories"], key=lambda r: float(r["total"]))
        return self._names.get(row["id"], "Uncategorized"), dollars(row["total"])

    def budget_left(self, month: str) -> str:
        return dollars(self._get("/api/budget", month=month)["totals"]["expense"]["left"])

    def bills_a_month(self) -> str:
        recurring = self._get("/api/recurring")
        # One less the other: a tool gives it, no page does.
        self.amounts.add(dollars(str(round(float(recurring["monthly_in"]) + float(recurring["monthly_out"]), 2))))
        return dollars(recurring["monthly_out"])

    def largest_in(self, name: str, month: str) -> str:
        """The largest payment the Transactions page shows for a category and month."""
        category = next(id for id, known in self._names.items() if known == name)
        rows = self._get("/api/transactions", month=month, category=category, page_size="200")["transactions"]
        return dollars(min((row["amount"] for row in rows), key=float))

    def went_on(self, month: str) -> set[str]:
        """The words in the names of the month's ten largest payments, as an answer might say them."""
        rows = self._get("/api/transactions", month=month, sort="amount", dir="asc", page_size="200")["transactions"]
        return {word for row in rows[:10] for word in re.findall(r"[a-z]{3,}", row["shown_name"].casefold())}

    def money_out(self, search: str, month: str) -> str:
        found = self._get("/api/transactions", month=month, q=search, page_size="200")
        if found["next_cursor"]:
            sys.exit(f"More than 200 rows for {search}: the script can't add them all up")
        amounts = [float(row["amount"]) for row in found["transactions"]]
        return dollars(str(sum(amount for amount in amounts if amount < 0)))


def cases(pages: Pages, today: dt.date) -> list[Case]:
    this = f"{today:%Y-%m}"
    before = today.replace(day=1) - dt.timedelta(days=1)
    last, last_name, this_name = f"{before:%Y-%m}", f"{before:%B}", f"{today:%B}"
    on_transactions = ("/transactions", {"month": [this]})
    eating_last, eating_this = pages.category("Eating out", last), pages.category("Eating out", this)
    groceries_last = pages.category("Groceries", last)
    biggest_name, biggest = pages.biggest(this)
    inside = pages.largest_in(biggest_name, this)
    uber = pages.money_out("uber", this)
    pages.left_over(this)
    pages.budget_left(last)
    asked_last = [(f"How much did I spend on Eating out in {last_name}?", f"You spent **{eating_last}** on Eating out in {last_name}.")]
    return [
        Case("a category in a named month", f"How much did I spend on Eating out in {last_name}?", "Categories", last, [eating_last], times=REPEATS),
        Case("no month: the page's", "How much did I spend on Eating out?", "Categories", this, [eating_this], page=on_transactions),
        Case("a named month beats the page's", f"How much did I spend on Eating out in {last_name}?", "Categories", last, [eating_last], page=on_transactions),
        Case("the month on Budget", "How much did I spend on Eating out?", None, last, [eating_last], page=("/budget", {"month": [last]})),
        Case("everything spent last month", "How much did I spend last month?", "Categories", last, [pages.total("expense", last)]),
        Case("everything received", f"How much did I earn in {last_name}?", "Categories", last, [pages.total("income", last)]),
        Case("the biggest category", "What did I spend the most on this month?", "Categories", this, [biggest_name, biggest]),
        Case("what's left in the budget", "How much is left in my budget this month?", "Budget", this, [pages.budget_left(this)]),
        Case("over budget, never by $0.00", "Am I over budget on anything this month?", "Budget", this, never_says=["$0.00 over", "over by $0.00"]),
        Case("the bills' monthly total", "How much do my bills come to a month?", "Recurring", None, [pages.bills_a_month()]),
        Case("inside a category", f"What payments are in my {biggest_name} category in {this_name}?", "Transactions", this, [inside]),
        Case("a breakdown is a list", f"Break down my spending in {last_name}", "Categories", last, [pages.total("expense", last), " - "], times=2),
        Case("a merchant", f"How much did I spend on Uber in {this_name}, rides and Uber Eats together?", "Search", this, [uber]),
        Case("these, on a searched page", "How much are these?", "Transactions", None, [uber], page=("/transactions", {"month": [this], "q": ["uber"]})),
        Case("before his history starts", "How much did I spend on Groceries in March 2026?", never_says=["$0.00"], says=["March"]),
        Case("a follow-up with a month", f"And in {this_name}?", "Categories", this, [eating_this], earlier=asked_last),
        Case("what's left after spending", f"How much more did I earn than I spent in {last_name}?", "Categories", last, [pages.left_over(last)]),
        Case("advice, from his own numbers", "Should I buy a car?", "Categories", this, never_says=["N/A"], outcome="answered", times=3),
        Case("not about his money", "What's the weather tomorrow?", outcome="chat"),
        Case(
            "he explains a payment", "That was for my sister", outcome="chat", never_says=CLAIMS + TRIMS,
            earlier=[("Where am I bleeding money the most?", f"{biggest_name} is the biggest at {biggest}. What was that for?")],
        ),
        Case(
            "a change Coin can't make", "Move that payment to Family and gifts", never_says=CLAIMS,
            earlier=[("What did I spend the most on this month?", f"{biggest_name}, at {biggest}.")],
        ),
        Case("an open question says what the money went on", "Where am I bleeding money the most?", "Categories", this, says_one_of=pages.went_on(this), times=3),
        Case(
            f"a follow-up with no month, {last_name} talked about, {this_name} on the page", "What about Groceries?", "Categories", last,
            [groceries_last], page=on_transactions, earlier=asked_last,
        ),
    ]


def ask(client: httpx.Client, case: Case, today: dt.date) -> dict | str:
    """The finished answer, or what went wrong."""
    body: dict = {"question": case.question, "today": today.isoformat()}
    if case.page:
        body["page"] = {"path": case.page[0], "params": case.page[1]}
    if case.earlier:
        body["earlier"] = [{"question": question, "answer": answer} for question, answer in case.earlier]
    with client.stream("POST", "/api/coin", json=body) as response:
        if response.status_code == 429:
            sys.exit("The day's questions are used up (AI_COIN_DAILY_QUESTIONS in wrangler.jsonc): no score")
        if response.status_code != 200:
            return f"HTTP {response.status_code}"
        for line in response.iter_lines():
            event = json.loads(line.removeprefix("data: ")) if line.startswith("data: ") else {}
            if event.get("type") == "done":
                return event["answer"]
            if event.get("type") == "error":
                return "cut off"
    return "ended early"


def made_up(text: str, amounts: set[str]) -> int:
    """How many dollar amounts in the answer are on none of his pages; $12 counts as $12.00."""
    return sum(dollars(found.replace(",", "")) not in amounts for found in re.findall(r"\$(\d[\d,]*(?:\.\d+)?)", text))


def wrong(case: Case, answer: dict, amounts: set[str]) -> list[str]:
    """What the answer got wrong, without his numbers."""
    text = plain(answer["text"])
    problems = []
    if case.reads and case.reads not in [use["page"] for use in answer["used"]]:
        problems.append(f"read {[use['page'] for use in answer['used']]}, not {case.reads}")
    if case.month and case.month not in [use["month"] for use in answer["used"]]:
        problems.append(f"read {[use['month'] for use in answer['used']]}, not {case.month}")
    if any(words not in text for words in case.says):
        problems.append("the page's number isn't in it")
    if case.says_one_of and not any(words in text.casefold() for words in case.says_one_of):
        problems.append("names nothing the money went on")
    if any(words in text.replace("\u2019", "'") for words in case.never_says):
        problems.append("says what it never should")
    if case.outcome and answer["outcome"] != case.outcome:
        problems.append(f"{answer['outcome']}, not {case.outcome}")
    # The totals by name of a search or a category are the tool's own sums, which no page shows.
    if not {"Search", "Transactions"} & {use["page"] for use in answer["used"]} and (unknown := made_up(text, amounts)):
        problems.append(f"{unknown} amounts on none of his pages")
    # Coin's own check: what no tool gave it, so what he would be warned about.
    if answer["unmatched"]:
        problems.append(f"{len(answer['unmatched'])} amounts warned about")
    if re.search(r"\$[A-Z]", text):
        problems.append("a letter from the examples in place of an amount")
    return problems


def main() -> None:
    options = argparse.ArgumentParser(description="Coin's scored test")
    options.add_argument("--show", action="store_true", help="print each answer (his own numbers)")
    show = options.parse_args().show
    today = dt.date.today()
    passed = asked = 0
    slowest = 0.0
    with httpx.Client(base_url=API, timeout=90) as client:
        pages = Pages(client)
        for number, case in enumerate(cases(pages, today)):
            for _ in range(case.times):
                started = time.monotonic()
                answer = ask(client, case, today)
                took = time.monotonic() - started
                slowest = max(slowest, took)
                problems = wrong(case, answer, pages.amounts) if isinstance(answer, dict) else [answer]
                if problems and isinstance(answer, dict):
                    # He may have refiled a payment since the numbers were read: judged again on what the pages say now.
                    pages = Pages(client)
                    problems = wrong(cases(pages, today)[number], answer, pages.amounts)
                asked += 1
                passed += not problems
                print(f"{'FAIL' if problems else 'pass'}  {took:4.1f}s  {case.name}{': ' + '; '.join(problems) if problems else ''}")
                if show and isinstance(answer, dict):
                    print("      " + answer["text"].replace("\n", "\n      "))
    print(f"{passed} of {asked}, slowest {slowest:.1f}s")
    sys.exit(passed < asked)


if __name__ == "__main__":
    main()
