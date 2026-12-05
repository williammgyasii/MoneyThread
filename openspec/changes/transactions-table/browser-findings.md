# Browser findings: transactions-table

Spec: `apps/web/e2e/transactions.e2e.ts`, against the local stack on prod-copy (read-only, nothing to clean up).

## 2026-12-04, groups 4–7

- Headless (`npm run test:e2e:transactions`): 28 passed, 4 skipped (desktop-only or phone-only cases), 1.9 min.
- Watch (`npm run test:e2e:transactions:watch`): 15 passed, 1 skipped, 1.1 min.
- Screenshots: `e2e/results/transaction-sheet-desktop.png`, `transaction-sheet-phone.png`, `transactions-*.png`.

Findings:

- WHEN the spec read a column by its header on a phone THEN it skipped hidden headers and read the Category cell as
  Amount, so the phone sort check compared zeros and passed without checking. Fixed: columns are found among every
  header cell. (fixed)
- WHEN you pick an account THEN the spec read the rows before the filtered page arrived (the address changes before
  React re-renders). Fixed: it waits for the filtered response. The app was right. (fixed)
- WHEN the sheet opens on a phone THEN it covered only three quarters of the screen. Fixed: full width on phones.
  (fixed; seen in the screenshot, not asserted)
- WHEN a link opened the sheet and you open the other side THEN Escape stepped back past the page. Fixed and unit
  tested before the browser run. (fixed)
