# Make a transaction recurring

**Story.** As William, I want to say from a transaction's ⋯ menu that it repeats, so that Recurring, the calendars and
Coin know about it now, instead of after Plaid has seen it three times.

**Acceptance.** On localhost against prod-copy: on **Transactions**, William opens ⋯ on **Learnhub** (Dec 25) and clicks
**Make recurring**. He leaves **Monthly**, types "For my sister" and saves. **Recurring** shows Learnhub paid on
Dec 25 and due on Jan 25, with "For my sister" under it. ⋯ on Learnhub now offers **Stop recurring**.

## Why now

Learnhub has one payment (Dec 25) and isn't on Recurring. The page shows only what Plaid spots, and Plaid calls a
monthly stream `MATURE` after at least 3 payments (Plaid, Transactions API, `/transactions/recurring/get`, read
2026-12-27). He knows on the first one.

## Cast

- **Learnhub, monthly.** One payment so far. Marked monthly: next Jan 25. When January's charge arrives, it's ticked
  and the next date is a month after it.
- **Google, a different amount each month.** $12, then $15. Both count: the name decides, not the amount.
- **A second Learnhub purchase mid-month.** Twelve days after the payment. It stays a normal transaction and the next
  date doesn't move.
- **Learnhub is late.** Jan 25 passes with nothing. The day shows "Not in yet", as for Plaid's.
- **Plaid catches up.** After the third payment Plaid spots Learnhub too. He still sees one Learnhub, his.
- **TapTap Send, filed as a transfer.** He marked it, so it shows, though Plaid's transfers never do.
- **He stops paying.** **Stop recurring** moves it to **Hidden**, where **Show again** brings it back.
- **A wrong click.** He stops it, then **Remove** in **Hidden** forgets it.
- **Not his row.** Another person's transaction id answers 404.

## Rules

- He decides: a mark needs no confirming, and Plaid can't undo it.
- A payment belongs to a mark by **its name and whether it's money in or out**, in any of his accounts.
- Only the charge near a due date counts as that period's payment.
- One name shows once on Recurring, whoever found it.
- "What's it for?" is optional, and is his own words.
- Nothing the bank sent changes, and no total or budget changes.

## Decisions taken (William, 2026-12-27)

- Match by name, not amount, and whoever it's for: "as long as I'm paying, it's a recurring transaction".
- A mid-month extra from the same name doesn't count.
- Coin reads the same list, with what it's for.

## Questions

None open.

## Capabilities

### New Capabilities
- `make-recurring`: marking a transaction as recurring, and how its payments and next date are worked out.

### Modified Capabilities
None.

## Impact

- API: a `recurring_marks` table (migration 0017); `POST /api/recurring`; the existing answer endpoint takes a mark too.
- Web: the row's ⋯ menu; Recurring shows what it's for.
- Coin (`feature/coin`): its recurring tool passes on what it's for; its own migration becomes 0018.
- Not in this change: "what's it for" on a payment Plaid found.
