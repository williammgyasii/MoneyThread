# Browser findings: own-categories

## Group 1: the table says when (12-05, local stack on prod-copy)

`npm run test:e2e:own-categories`: 6 passed (desktop and phone), with `transactions` and `data-freshness`: 38 passed,
4 skipped (skipped before this change), 2.2 min. Watch run (`:watch`, headed, desktop): 3 passed, 11 s.

- WHEN a row was first stored 2 hours ago and the next 25 hours ago THEN only the first is tagged New. Pass.
- WHEN Transactions opens THEN no request goes to `/api/transactions/seen`. Pass.
- WHEN the bank gave a time THEN it shows under the date ("Dec 4, 2026" over "7:12 AM"); other rows show just the
  date. Pass: 3 of the first 50 rows have a time.
- Fixed: `transactions.e2e.ts` "every date carries its year" read the whole cell, which now holds the time too. The
  check now matches the date, then the time when there is one, exactly.
- Look (screenshot `e2e/results/own-categories-time-desktop.png`): a row with a time is a line taller; the rest are as
  before. With the real data and no change to the answer, two rows that arrived in the last day are tagged New.

## Groups 2–10: the short list, totals, month tags, Home (12-05, local stack on prod-copy)

`npm run test:e2e:own-categories` (desktop, while building, one group at a time): groups 3, 5–10 each green after
their fixes. Full spec before hand-over: 22 passed, 1 skipped (the phone-only test), desktop. Watch run
(`:watch`, headed, desktop, slowMo 400): 22 passed, 1 skipped, 2.7 min. `transactions.e2e.ts` menu tests: pass.

- WHEN the Categories page opens THEN it shows this month's tag picked and Expenses, Income and Transfers tables,
  transfers dimmed with "Not counted as spending or income". Pass.
- WHEN he clicks a category's amount THEN Transactions lists exactly that category's settled rows in those months, and
  their sum is the amount shown (checked against `/api/categories/totals`). Pass.
- WHEN he tags Nov and Oct on Transactions and reloads THEN both tags stay picked and only those months' rows show;
  Clear all goes back to All. Pass.
- WHEN he opens Account, Category or Type THEN each is a menu (checkbox and radio items), Category grouped by type
  with counts for the tagged months; Type stays open while he picks. Pass.
- WHEN Home opens THEN Spending in December equals the Categories page's Expenses total, the same categories in the
  same order, and "By category" goes to Categories. Pass.
- Fixed (test): the closing Category menu still matched `getByRole('menu')` when the next one opened. The test now
  waits for no menu, then one. Escape closes the menu; proven with a probe.
- Fixed (test): Group 3's "pick a category" used the old checkbox role after the menus moved to DropdownMenu.
- Fixed (test): Groups 5 and 6 open the "Edit categories" dialog first, since the page is now the table.
- Open, to discuss: a picked category with no rows in the tagged months drops out of the Category menu, but its chip
  stays and can be removed.
- Look (screenshots in `e2e/results/`): `own-categories-menus-desktop.png` shows the grouped Category menu with
  counts and a tick; `own-categories-page-desktop.png` the editor over the table; `own-categories-home-desktop.png`
  stops just above the Spending card, so the card's layout is seen only in the watch run, not in a saved shot.

## Groups 11–13: the category sheet, Rules on Transactions (12-05, local stack on prod-copy)

Spec `e2e/own-categories.e2e.ts`, desktop. Groups 8, 10, 11: 4 passed. Groups 6, 13: 3 passed (1.0m), 0 leftover
test rules. Whole spec, watch run (headed Chrome): 24 passed, 1 skipped (the phone-only test), 3.0m.

- WHEN he clicks Eating out on Categories THEN a side sheet opens with Spent and Rows equal to the page, a bar per
  month for the last 6, the top merchants, and a table whose rows add up to the total. Pass.
- WHEN he reloads with the sheet open THEN it stays open; Escape closes it and the address loses `?open=`. Pass.
- WHEN he clicks See all in Transactions in the sheet THEN Transactions opens filtered to that category. Pass.
- WHEN he opens Rules on Transactions and adds a rule that matches nothing THEN "Rule saved. It moved 0 rows." and the
  rule is listed; deleting it says "Rule deleted. 0 rows went back."; Edit categories has no Rules list. Pass.
- Changed (William, 12-05): the in-place dropdown under each category was replaced by the sheet ("no transactions
  should load in a sidehset for the categories", then "with its own small table and dashboard").
- Fixed (test): a screenshot caught the bars mid-animation; the test now waits until the tallest bar is over 60 px.
- Fixed (test): cleanup read the rules response as a list; it is `{rules: [...]}`.
- Open, to know: Group 6's "rule moves a row" test reads the rule the test before made, so it passes only when the
  whole describe runs, not alone with `-g`.
- Look: `own-categories-sheet-desktop.png` (the sheet) and `own-categories-rules-desktop.png` (the Rules sheet).

## Group 14: an archived category takes no new rows (12-10, local stack on prod-copy)

Spec `e2e/own-categories.e2e.ts`, desktop, `-g "Group 5"` (the new case sits with archiving): 4 passed (26.8s).

- WHEN he clicks Archive Other THEN the editor says "Other catches rows nothing else fits, so it can’t be archived."
  and Other stays in the list. Pass.
- Fixed (setup): the first run failed on Google One because the stack had started on dev data, not prod-copy
  (`MONEYTHREAD_DATA=prod-copy`); its cleanup removed the Second job it made on dev. Re-run on prod-copy passed.
- Where a new row goes once its category is archived has no browser case: no sync brings a new row on demand, so the
  live-API test (hand a row back with Transport archived → Other) proves it.

## 2026-12-12: the Rules sheet holds long rules (`npm run test:e2e:rules-sheet`)

7 passed, 1 skipped (the phone-only test on desktop), 33 s, on prod-copy.

- WHEN a rule is as long as a bank description THEN the sheet no longer runs off the screen: **fixed**. The list was a
  grid whose column grew to the longest unbroken line (`grid-cols-1` lets it shrink); before, a Delete button sat at
  x = 1820 on a 1280-wide screen, and his own "Deposit from 360 Checking…" rule already overflowed.
- WHEN the list opens THEN each rule has its number, a line between rules, and its category as a badge: **fixed**.
- WHEN categories are still loading THEN no rule says "a category that's gone": **fixed** (it said so for a moment).
- WHEN the sheet opens on a phone THEN it takes the whole width: **fixed** (it took three quarters; badges read "Ch…").
- WHEN Group 13 runs first after the API reloads THEN it can time out waiting for the list: **open, local only**. The
  Python Worker restarts after files in `apps/api` change; the rerun passed.
