## 1. He sets a budget and sees this month against it

API:
- [x] 1.1 Migration 0009: `categories.monthly_budget numeric(14,2)` null, check `> 0`; dev and prod-copy
- [x] 1.2 `categories_store`: read `monthly_budget`; `set_monthly_budget`
- [x] 1.3 `budget_sheet`: budgeted rows (actual, amount, left), Not budgeted (actual), archived and transfer left out,
      totals (expenses budgeted, spent, left; income expected, received)
- [x] 1.4 `set_budget`: 404 for a stranger's category, 422 for a transfer category or an amount ≤ 0
- [x] 1.5 Routes `GET /api/budget`, `PUT /api/categories/{id}/budget`; live-API tests

Web:
- [x] 1.6 `features/budgets`: schema, api, `BudgetPage` at `/budget`, sidebar link under Planning
- [x] 1.7 `BudgetRow` (spent of budget, left or over, a bar), Not budgeted list, totals
- [x] 1.8 `SetBudget`: Set budget, change, clear; errors shown
- [x] 1.9 Playwright (desktop): set his biggest expense, the row and the totals show it, reload keeps it, clear it

## 2. Each row's colour says where it stands

- [x] 2.1 `standing`: on_track, ahead (amber), over; income reached or short; ended month never ahead
- [x] 2.2 `month_elapsed`; the sheet sends `standing` per row
- [x] 2.3 Web: bar colour from `standing`, and the words ("on pace to go over", "over")
- [x] 2.4 Playwright (desktop): a budget below the month's spend reads over and red

## 3. A new budget is prefilled

- [x] 3.1 `prefill`: larger of last month and this month so far, rounded up, null at zero; income from money in
- [x] 3.2 The sheet sends `suggested` on each Not budgeted row (this month only); a past month skips last month's read
- [x] 3.3 Web: Set budget opens holding the suggestion
- [x] 3.4 Playwright (desktop): Set budget on a category opens with its suggestion

## 4. He steps between months

- [x] 4.1 `GET /api/budget` answers 422 for a month after this one
- [x] 4.2 Web: `MonthStepper` with `?month=`; no step past this month
- [x] 4.3 Playwright (desktop): step back to November, reload stays there, past bars green or red

## 5. Income counts when it lands (William, 12-10)

- [ ] 5.1 Income received is the money that has landed; a paycheck still to come is shown as expected, never added
      to what he has. Recurring's projection (Plaid's next date stepped by frequency) is for planning ahead only
- [ ] 5.2 Expected income for the month from his recurring pay (e.g. weekly First Choice → 4 or 5 paydays)

## Ship

- [ ] 6.1 Full API suite, pyright, web tests, tsc, oxlint, build; the whole Playwright spec, then the watch run
- [ ] 6.2 `prod-plan.md` complete; `browser-findings.md` for each group
