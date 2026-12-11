## Context

Categories are William's own since `own-categories` (released v0.5.0, 12-10). `transactions_store.totals_by_category`
already adds up a reader's settled rows per category for the months asked, refunds net; the Categories page and
Home both use it. History starts on Nov 23, 2026, so November holds only 8 days of rows.

## The tree

```
Budgets (root: the acceptance in proposal.md)
├── 1. He sets a budget and sees this month against it     PUT budget, GET budget, the page, Not budgeted
├── 2. Each row's colour says where it stands              pace policy: green, amber, red; income reached
├── 3. A new budget is prefilled                           larger of last month and this month so far
└── 4. He steps between months                             ?month=, past months green or red, no future
```

## Seams

| Piece | Layer | Name and shape |
|---|---|---|
| The amount | migration 0009 | `categories.monthly_budget numeric(14,2) null` (the `MONEY` type every amount uses), check `> 0` |
| Read | store `categories_store` | `CATEGORY_COLUMNS` gains `monthly_budget`; `Category.monthly_budget: Decimal \| None` |
| Write | store `categories_store` | `set_monthly_budget(connection, category_id, amount: Decimal \| None)` |
| Policy (pure) | `budgets/standing.py` | `standing(type, actual, amount, *, elapsed: Fraction \| None) -> Standing` where `Standing = "on_track" \| "ahead" \| "over" \| "reached" \| "short"`; `elapsed` is None for a month that has ended |
| Policy (pure) | `budgets/standing.py` | `month_elapsed(month, today) -> Fraction \| None`; `prefill(type, last_month, so_far) -> Decimal \| None` |
| Policy (pure) | `budgets/sheet.py` | `budget_sheet(categories, totals, last_month, month, today) -> BudgetSheet` (rows, not budgeted, totals) |
| Use case | `budgets/budgeting.py` | `load_budget(database, user, month, today)`; `set_budget(database, user, category_id, amount)` raising `NotFound`, `NotBudgetable` |
| Routes | `budgets/routes.py` | `GET /api/budget?month=YYYY-MM&today=YYYY-MM-DD`; `PUT /api/categories/{id}/budget` with `{"amount": "300.00" \| null}` |
| Web | `features/budgets/` | `BudgetPage` (route `/budget`, sidebar under Planning), `BudgetRow`, `SetBudget`, `MonthStepper`; `api.ts`, `schemas.ts` |

Why a `budgets` area and not more of `categories`: the page is its own use case (a month against amounts), and
`categories/routes.py` is already the largest routes file. The area reads `categories_store` and
`transactions_store`, so `test_import_rules.py` gains `("budgets.budgeting", "categories.categories_store")` and
`("budgets.budgeting", "transactions.transactions_store")`.

Why `PUT .../budget` and not a field on `PATCH /categories/{id}`: the patch treats a missing field and `null` alike
("not given"); a budget needs `null` to mean "clear it". One small endpoint says that plainly.

## Reads per page load

Three, all on indexes the Categories page already uses:
1. the reader's categories (`list_categories`, with the new column);
2. `totals_by_category` for the month shown;
3. `totals_by_category` for the month before it, for the prefill. Only needed for this month; a past month skips it.

Measured on prod-copy, 12-10 (`EXPLAIN (ANALYZE, BUFFERS)`, his user, December): `totals_by_category` runs in
0.25 ms, 28 shared buffers, all hits. December's 89 rows come from a bitmap scan on `ix_transactions_account_id_date`;
accounts, bank links and categories are a handful of rows each, hashed. Nothing to fix. Prod holds the same rows as
the copy, so it reads the same.

## Every writer of `monthly_budget`

| Path | Writes it? |
|---|---|
| `set_budget` (PUT) | yes: the only writer; refuses transfer categories and amounts ≤ 0 |
| `add_starter`, `add_category` (creators) | no: the column defaults to null, so every new category starts unbudgeted |
| `change_category` (rename, move type, archive) | no; **a move to Transfer** keeps the amount but the page ignores transfer categories, and moving back restores it |
| `delete_category` | removes the row with its amount |
| `file_categories.py` | no |

## Decisions

- Amber uses the share of the month gone: `day ÷ days in month`, counting today as gone. On Dec 10, 10/31.
- `actual` for an expense is money out as a positive number (`-total`); a refund-heavy month can make it negative,
  which reads as "on track".
- Prefill: `ceil(max(last_month_actual, so_far_actual))` in whole dollars, null when that's ≤ 0.
- The `today` query parameter, as on the summary route, so the page and the tests agree on the reader's day.

## Risks / Trade-offs

- One amount for every month means raising a budget in December also changes how November reads. Accepted for v1
  (decision 2); per-month amounts would need a table.
- Pending charges aren't counted, so "left" runs a day or two high until they settle. Same as Categories.
