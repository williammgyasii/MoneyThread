# Budgets: browser findings

Spec: `apps/web/e2e/budgets.e2e.ts`, on the local stack with prod-copy data.

## Group 1 (12-10)

`npx playwright test e2e/budgets.e2e.ts`: 5 passed, 3 skipped (the phone skips the tests that change data), 18 s.
afterAll put the budget back and checked that every category's amount matches what it was before.

- WHEN he opens Budget from Planning THEN his income and expense categories are under Not budgeted, each with this
  month's total. Pass.
- WHEN he sets 300 on his biggest expense THEN it moves into Expenses as "$472.01 of $300.00", with "$172.01 over"
  and the Spent total, and a reload keeps it. Pass. Screenshot: `e2e/results/budgets-set-desktop.png`.
- WHEN he changes it to 275.5 and then clears it THEN it reads "$275.50", and cleared it goes back to Not budgeted. Pass.
- WHEN he types 0 THEN the box says what an amount looks like and nothing is sent. Pass.
- Fixed in group 2: the over-budget bar was drawn in the category's colour; it now takes its standing's colour.

## Group 2 (12-10)

`-g "Group 2" --project=desktop`: 2 passed, 7 s.

- WHEN his biggest expense gets a budget of half what it has spent THEN the bar is red (`rgb(200, 68, 58)`, the
  loss colour) and the row reads "… over". Pass. Screenshot: `e2e/results/budgets-over-desktop.png`.
- WHEN the budget is far above the spend THEN the bar is green (`rgb(31, 143, 99)`). Pass.
- Amber is proven by the unit tests (Dec 10, $186.10 of $300); on the copy it depends on the day, so the browser
  spec doesn't pin it.

## Group 3 (12-10)

`-g "Group 3" --project=desktop`: 1 passed, 4 s. Writes nothing (the box is closed with Escape).

- WHEN he opens Set budget on his biggest expense THEN the box holds the API's suggestion in whole dollars, at least
  this month's spend rounded up. Pass. Screenshot: `e2e/results/budgets-prefill-desktop.png`.

## Group 4 (12-10)

`-g "Group 4" --project=desktop`: 2 passed, 5 s.

- WHEN he steps back to November THEN the address reads `?month=2026-11`, the heading says November 2026, a reload
  stays there, and the bars are green or red, none amber. Pass. Screenshot: `e2e/results/budgets-last-month-desktop.png`.
- WHEN a month after this one is asked for THEN the API answers 422. Pass.
- To discuss: an expense whose refunds outran its spending reads as a negative amount under Not budgeted
  (Debt payments, -$288.52 in November). It's what the Categories page shows too; no change made.
