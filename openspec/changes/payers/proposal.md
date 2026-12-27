# Payers: one name for whoever pays me, however the bank writes it

**Story.** As William, I want MoneyThread to notice when two bank names are the same payer and ask me once, so that
each job I have shows as one payer with one name on every page, and Coin can tell my two jobs apart.

**Acceptance.** On localhost against prod-copy: after a sync, William opens **Transactions**. A bar at the top says
"These might be the same payer: **NORTH HARBOR HEA** and **NORTH HARBOR HEA DES:PAYROLL…**. Same payer?" with
**Yes** and **No**. He clicks **Yes**. The bar goes; the six North Harbor deposits from his two banks all show as
**NORTH HARBOR HEA**, on Transactions, Recurring and in search. Asked again after the next sync: nothing; the
answer is kept. Cedarlab (two deposits, one name) is never suggested: it has nothing to be merged with.

## Why now

On 12-13 William asked Coin "when is my next payday for my 2 jobs". Coin answered with North Harbor twice (one
paycheck split between two banks, written two ways by the banks) and missed Cedarlab. Coin read the Recurring page
correctly; the page itself had the wrong picture. Plaid gives no payer identity for these deposits (its
`counterparties` are empty on all eight), so MoneyThread has to work it out. This comes before Coin's memory
(William, 12-13): fix the source of truth first, then teach Coin.

## Cast

- **North Harbor, split pay.** One paycheck lands in bank A as "NORTH HARBOR HEA" one day and in
  bank B as "NORTH HARBOR HEA DES:PAYROLL ID:… INDN:… PPD" the next day. Both clean to "NORTH HARBOR HEA": one
  suggestion. He says Yes.
- **Cedarlab, one name.** Two deposits, both "CEDARLAB…" written the same way. No suggestion; it's already one.
- **He says No.** Two names that clean the same but are different payers. The No is kept; that pair is never
  suggested again, and nothing else is asked.
- **A new spelling later.** After Yes, a third North Harbor spelling arrives that cleans to the same name. It joins
  the payer he already confirmed; nothing is asked.
- **A transfer from his own checking.** "Online transfer from CHK …" lands in savings twice, written two ways. Not
  suggested: moving his own money isn't a payer.
- **Five suggestions after the first sync.** The bar shows one at a time; closing it hides it for now, not for
  good; the rest wait.
- **Money out isn't touched.** "UBER *TRIP" and "UBER *EATS" are never suggested: this change covers money coming
  in only (William, 12-13).

## Rules

- **The system suggests; William decides.** No two names become one payer without his Yes.
- **A No is kept.** A pair he said No to is never suggested again.
- **Suggestions come from what the bank sends**, found after each sync (scheduled, webhook or Refresh), not by Coin.
- **Money in only** for now: deposits, paychecks, refunds; not spending.
- **One name, worked out once.** The name a row shows is decided in one place in the API and sent as one field;
  no page or tool works it out on its own (12-13: today about 15 places each repeat `merchant_name ?? name`).
- **Nothing the bank sent is changed.** The bank's own text stays on the row; the payer is added beside it, and
  removing the payer brings the old names back.

## Slices

- **Group 1:** one name, worked out once: the API sends each row's and each recurring stream's name; every page
  and Coin read it; the copies go. Nothing a person sees changes yet (a refactor, proven by the current tests).
- **Group 2:** cleaning and suggesting: after a sync, money-in names that clean the same become a suggestion; the
  bar on every page asks; Yes makes one payer, No is kept.
- **Group 3:** the payer everywhere: Transactions, search, Recurring and Coin show the payer's name.
- **Later, not in this change:** money out; renaming a payer; Coin's memory ("Cedarlab and North Harbor are my
  jobs"), which builds on this.

## Decisions taken (William, 12-13)

- The system finds them, not Coin; Coin's memory comes after this.
- Clean the names, and always ask him; a bar at the top of whatever page he's on.
- A No is only remembered; nothing more is asked.
- Money in only.
- This change goes before Coin's groups 5 and 6, which wait.
- The name worked out in many places is fixed in this change (group 1).
- After Yes the payer is called by the **cleaned name** ("NORTH HARBOR HEA"); renaming is a later change.
- **A new spelling** that cleans to a name he already said Yes to **joins that payer on its own**.
- **Recurring keeps two rows** for a split paycheck (one per bank), both under the payer's name; one row is later.
- **The full list** (waiting suggestions, his Yes and No answers, with an undo) is a **Payers** sheet opened from a
  button on Transactions, next to **Rules**.
- **Transfers between his own accounts are left out** of suggestions, the way totals leave them out.

## Questions

None open.

## Impact

- API: a `payers` area (cleaning, suggestions, answers, the payer of each name); two tables (a migration); the
  sync calls it after filing; the transactions and recurring responses carry one name per row.
- Web: a bar in the app shell on every page; the pages read the one name; the copies of `merchant_name ?? name` go.
- Coin's tools read the same name; no change to how Coin answers.
- No change to the bank's data, to category rules (they still match the merchant or the bank's text), or to totals.
