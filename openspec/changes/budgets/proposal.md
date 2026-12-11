# Budgets: what each category may take this month, and what's left

**Story.** As William, I want to set a monthly amount on each of my expense and income categories and see, on one
Budget page, how much of it is spent or received and how much is left, so that I know mid-month whether I can
still say yes to dinner out, and whether this month's pay has all come in.

**Acceptance.** On localhost against prod-copy, on Dec 10: William opens **Budget** under Planning. He clicks **Set
budget** on Eating out (under Not budgeted): the box holds $187, the larger of November's and December's spend so
far, rounded up; he types $300 and it saves. The row reads "$186.10 of $300.00 · $113.90 left" with
an amber bar, because a third of the month is gone and over 60% is spent. Paycheck reads "$2,400.00 of $4,800.00
expected". He steps back to November: Eating out compares November's spend to the same $300. A reload keeps it all.

## Cast

- **Eating out, Dec 10, $300 budget, $186.10 spent.** 62% spent with 32% of the month gone: the bar is amber
  ("on pace to go over"), and the row says $113.90 left.
- **Transport, $250 budget, $261.40 spent.** Red bar, "$11.40 over".
- **Groceries, no budget yet.** It sits under **Not budgeted** with its spend ($148.20), so no spending is hidden.
  He clicks **Set budget**; the box holds $149 (December's $148.20 so far beats November's 8 days, rounded up), and
  he saves it as is.
- **Paycheck, income, $4,800 expected.** The first paycheck ($2,400) is in: "$2,400.00 of $4,800.00", no amber
  or red, since pay comes in lumps and a pace means nothing for it. Green once $4,800 is in.
- **A refund of $40 in Shopping.** Shopping's spend drops by $40 (refunds net, decision 14 of `own-categories`),
  so the bar shrinks.
- **He steps back to November.** Each row compares November's spend to today's amount (one amount for every month);
  bars are green or red only, no amber, since the month is over.
- **He clears Eating out's amount.** It goes back under Not budgeted; nothing else changes.
- **He archives Coffee, which had a $60 budget.** Coffee leaves the Budget page; its amount is kept, and returns if
  he restores Coffee.

## Rules

- A budget is one amount per category, the **same every month** (past and future), until he changes it.
- **Expense and income** categories can have one; transfer categories can't (they're moves, not money spent).
- Spent is the category's month total as the Categories page counts it: settled rows only (a pending charge can
  still change or vanish), refunds net.
- **Nothing carries over**: every month starts at its full amount.
- **Expense colours:** green while on pace, **amber** when the spent share is ahead of the month's elapsed share
  (spent ÷ budget > day ÷ days in month) and not yet over, **red** when over. Past months: green or red only.
- **Income** shows received of expected, green once reached, no amber or red.
- A category with no amount shows under **Not budgeted** with its spend, never left out.
- An archived category leaves the page and keeps its amount.
- Totals at the top: expenses budgeted, spent and left; income expected and received.

## Capabilities

- `budgets` (new): a monthly amount per category, the Budget page, spent and received against it per month.

## Decisions (William, 12-10)

1. Its own **Budget** page under Planning, not a column on Categories.
2. One amount per category, the same every month. Different amounts per month later.
3. No rollover in this version.
4. Expense and income categories.
5. A new budget is prefilled with **the larger of last month's total and this month's so far** for that category,
   rounded up to whole dollars (history starts Nov 23, so November alone would prefill too low in December).
   Blank when both are zero. Income prefills the same way, from money in.
6. Over budget shows as colour only (green, amber, red); no notice on Home.
7. The page shows **one month at a time**: this month first, arrows back and forward; no month after this one.
8. The amount is a nullable **`monthly_budget` column on `categories`**. Per-month amounts, if they come, get a
   table then.

## Questions

None open.

## Impact

- API: migration 0009 (the amount), `GET /api/budget?month=`, `PUT /api/categories/{id}/budget`; a new `budgets` area.
- Web: a Budget page and sidebar link under Planning.
- No change to filing, totals or Home.
