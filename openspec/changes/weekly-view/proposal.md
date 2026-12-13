# weekly-view

## Story

As **William, who is paid by the week**, I want **to see a month's transactions week by week, and a category's
spending per week**, so that **I can tell which paycheck came in this week and how much went to Family & Friends in
the first week of December**.

## Acceptance scenario

William tags **December** on Transactions. Week tags appear: **Dec 1–6, Dec 7–13, Dec 14–20, Dec 21–27, Dec 28–31**.
The table, newest first, is split under week headers, each with its money in and out. He picks **Dec 7–13** and only
that week's rows stay. He opens **Family & Friends** from Categories with December tagged and sees a bar per week.

## Cast

- **Ama's paycheck lands Friday Dec 12**: tagged December, it sits under **Dec 7–13**, whose header says **In $1,240.00**.
- **Kofi sorts by amount**: the week headers go away; a week header between a $900 and an $899 row means nothing.
- **William tags November and December**: no week tags; two months' weeks side by side would be ten tags.
- **A week across two months** (Mon Dec 29 – Sun Jan 4): December shows **Dec 28–31**, January shows **Jan 1–4**.
- **William searches "rides" in December**: rows show without week headers (search also finds rows by meaning, which
  a week total can't count).
- **A link to Dec 7–13 opened after untagging December**: the week is dropped, not sent.

## Rules

- A week runs Monday to Sunday, clipped at the month's edges.
- Week tags show only when exactly one month is tagged; picking one filters to it, picking it again clears it.
- Week headers show only when one month is tagged, the table is sorted by date, and nothing is searched.
- A header's money in and out add up every row under the filters in that week, not just the rows loaded so far.
- The category sheet shows a bar per week when exactly one month is tagged, a bar per month otherwise.

## Questions

None (week start Monday, clipped at month edges: William, 12-12).
