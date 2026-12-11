# Your own categories, and a table that says when

**Story.** As William, I want every transaction filed under categories I chose, grouped as income, expenses and
transfers, and fixed with one click on the table, so that the calculations and budgets that come next count my money
the way I think about it, not the way Plaid guesses.

**Acceptance.** On localhost against prod-copy: the table shows each row's time when the bank gave one and a New tag
for 24 hours; William clicks a TapTap Send row's category, picks **Family support** (Expense → Family), says "always",
and every TapTap Send row (past, and the next one a sync brings) shows Family support. A Refresh changes none of it.

## Cast

- **A Chase coffee at 9:12 AM, stored at 10:41.** The table shows "Dec 5 · 9:12 AM" and a **New** tag until 10:41
  tomorrow. A Bank of America row has no time from the bank: just "Dec 5".
- **Google One files as Services.** William clicks the cell, picks **Subscriptions** (Expense → Bills). That row
  changes; the next Google One charge still comes in as Services.
- **TapTap Send under four names.** William makes a rule "description contains TAPTAP or Tap Tap → Family
  support". All four kinds of row move now, and the next one arrives filed.
- **He fixes one row by hand, then a sync comes.** Plaid re-sends the row as `TRANSFER_OUT_WIRE`; his choice stays.
- **He adds "Second job" under Income.** It shows in the picker at once; no Plaid code points to it.
- **He opens Categories on Dec 5.** December and November are tagged; Transport reads $212.40 across 9 rows, Eating
  out $186.10. He clicks $212.40 and Transactions opens with Transport and those two months.
- **He clicks Transport (Dec 5, December tagged).** Its sheet opens on the right; under the dashboard, a small table:
  the Uber on Dec 3 ($18.20), the Lyft on Dec 1 ($9.40), and the rest, newest first, adding up to $212.40.
- **In Transport's sheet** $212.40 across 9 rows, $23.60 a row; up $40.10 on November; a bar per month from
  July to December, December highlighted; Uber on top of the merchants with $121.00.
- **He tags All and opens the sheet.** The figures cover every month; the comparison is this month against last.
- **A category with one row, in a month he never spent in before.** The sheet shows it; November's bar is $0 and the
  comparison says "new this month", not "up ∞%".
- **He wants a rule while looking at a row.** He clicks **Rules** on Transactions, then **Add a rule**; the Edit
  categories dialog no longer has a rules list.
- **He archives "Gambling".** It leaves the picker; the rows filed there keep it until he moves them.
- **Plaid sends a code we've never seen** (a v2 code, or a new one). The row lands in that group's catch-all, or in
  Other, never empty.

## Rules

- Three layers. **Type** is fixed: Income, Expense, Transfer. **Groups** and **categories** are William's.
- The starter list is Plaid's: its 18 top-level categories become groups, its detailed ones become categories,
  in plain words. Each Plaid code (v1 and v2) points to one category.
- Plaid's "transfer" groups are split by meaning: moves between his own accounts are Transfer; money sent to other
  people (wires, payment apps, cash out) is Expense; money received from others is Income.
- A row's category is chosen once per sync in this order: **his own pick, then his rules, then Plaid's code**.
  A sync never overwrites his own pick.
- Plaid's own category stays on the row, untouched, so a rule or map change can always be replayed.
- A row is New for 24 hours after MoneyThread first stored it. Rows stored before 2026-12-05 have no first-seen time
  and are never New.
- The time shown is the bank's: authorised time, else posted time. A `00:00:00` from the bank is not a time.
- Only Transfer rows are left out of spending (today's "hide own transfers" becomes "hide Transfer type").

## Capabilities

- `categories` (new): groups, categories, Plaid's codes mapped to them, a row's pick, rules.
- `transactions-table` (changed): time, 24-hour New, Columns button, cell edit of category.

## Decisions (William, 12-05)

1. Rules match the description or the merchant, "contains" or "is", case ignored. Amount or account conditions later.
2. When two rules match one row, the higher one in the list wins (William can reorder), **and the clash is flagged**:
   the row shows "2 rules match", and the Rules list marks both rules, so he can fix the overlap.
3. A new rule moves past rows too (every row not picked by hand), and says "moves 14 rows" before saving.
4. A hand pick beats every rule; "clear my pick" hands the row back.
5. The Categories panel opens from the picker's "Edit categories…", and there's a Categories page in the side menu.
6. ~~Home's spending card stays on Plaid's categories~~ (12-05, later): Home moves to his categories in this change,
   so Home and the Categories page never disagree.
7. (12-05, after groups 1–6 were built) Plaid's list (19 groups, ~120 categories) is too much to keep up with. The
   starter is a **short list of 17**, in **two layers: Type → Category** (no groups):
   Income: Paycheck, Other income · Expenses: Rent and utilities, Groceries, Eating out, Transport, Shopping,
   Bills and subscriptions, Health, Entertainment, Travel, Family and gifts, Fees, Debt payments, Other ·
   Transfers: Between my accounts, Credit card payments. Every Plaid code still points to one of them.
8. The Categories page is **what he spent, per category, by month**: month tags (last 6 + All; several add up),
   a table sorted by amount, and a click on an amount opens those transactions. Editing sits behind "Edit categories".
9. Transactions' Dates become the same month tags; its other menus use shadcn's Dropdown Menu.
10. Built into this change, before it ships to prod.
11. (12-05, after groups 7–10; revised the same morning) A category on the Categories page **opens a side sheet** with
    its own dashboard (total, count, average, a bar per month for the last 6, top merchants, this month against last)
    and a **small table of its rows** for the tagged months. Nothing opens in place: William, "transactions should load
    in a sidesheet". Same motion as the other sheets.
12. **Rules live on Transactions**: a Rules button opens a sheet with the list and Add a rule; the Edit categories
    dialog loses its copy.
13. Built as groups 11–13 of this change, shipped with it.
14. (12-10) **A refund lowers its category's spending**, Home's Spending card included, the way YNAB and Monarch file
    returns. **An archived category takes no new rows**: a rule or Plaid code pointing at it passes to the next match
    (next rule, Plaid's broader code, then Other); rows already in it stay. **Other can't be archived.** Group 14.

## Questions

None. Answered 12-05: the sheet's table shows **all** a category's rows, the next page loading at its end; "average" is per
row; "against last month" is the latest tagged month against the month before it (All: this month against last);
top merchants are the top 5 by amount, named as the table names a row.
