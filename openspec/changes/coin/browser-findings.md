# Coin: browser findings

## Group 1, 2026-12-12

`npm run test:e2e:coin` (desktop and phone, the real model on prod-copy): 7 passed, 1 skipped (moving pages under
Coin is a desktop case; on a phone Coin covers the page), 24 s.

- WHEN he asks "How much did I spend on Eating out in November?" THEN the answer holds the Categories page's
  number and says "How I got this: Categories, November 2026". **Pass** (3.9 s by `curl`, the same number as
  `/api/categories/totals`).
- WHEN he goes from Transactions to Budget THEN Coin stays open with its answer. **Pass** (desktop).
- WHEN Coin isn't answering (503) THEN it says so and the question stays in the box. **Pass**.
- WHEN he closes Coin THEN the page is all there is. **Pass**.
- WHEN the panel opened in Chrome THEN the page crashed ("destroy is not a function"): two effects returned what
  `focus()` and `scrollIntoView()` return, which React took as cleanups. jsdom returns nothing, so the unit tests
  missed it. **Fixed** (effects with a body), re-run green.
- WHEN Coin is open on a 1280-wide screen THEN the Transactions table is squeezed to about 660 px: the
  Description and Category headings overlap and Amount is cut off. **Fixed** (William, 12-12: always float): the
  panel is a drawer over the page's right edge, and the page keeps its full width. Re-run: 7 passed, 1 skipped.

## Group 2, 2026-12-12

`npm run test:e2e:coin`: 11 passed, 1 skipped, 49 s.

- WHEN December is tagged on Transactions and he asks "How much did I spend on Eating out?" THEN the answer holds
  the Categories page's December number and says "(the month on your page)". **Pass**.
- WHEN December is tagged and he asks about November THEN the answer is November's, with no "on your page".
  **Pass** (the question wins).

## William's try, 2026-12-12 (late)

What he saw, each **fixed** and re-run: `npm run test:e2e:coin`, 17 passed, 1 skipped, 1.7 min.

- WHEN he closed Coin and opened it again THEN the conversation was gone (the panel held it, and closing removed the
  panel). **Fixed**: the shell holds it; **New** clears it; a reload still does.
- WHEN he pressed Enter THEN nothing showed for up to 10 s (the API answers once the model has picked a page).
  **Fixed**: his question and three thinking dots show at once; the test checks both within 1 s.
- WHEN he asked "How much did I spend last month?" THEN Coin said it didn't have the total: the tool gave category
  lines only, and Coin may not add up. **Fixed**: the tool gives each kind's total; the test checks the bold total is
  the Categories page's expense total.
- WHEN Coin answered THEN it was one short line. **Fixed** (William: answer, then a breakdown): a sentence with the
  total in bold, up to six list lines, one line on what stands out. Screenshot: `e2e/results/coin-breakdown-desktop.png`.
- WHEN the new answers named the number twice (bold total and list line) THEN three older checks matched it twice and
  failed. **Fixed** in the tests: they check the first place the number shows; the number itself is still checked.
- Open: he saw red text once, either "cut off" or "isn't answering"; which one is not known yet.

## Group 3, 2026-12-13

`npm run test:e2e:coin`: 18 passed, 3 failed, 1 skipped, 4.8 min. After the fix, the failed ones re-run with
`-g "these|Eating out in November"`: 4 passed, 43 s.

- WHEN he asks "How much is left in my budget this month?" on Budget THEN the answer holds the Budget page's
  expense "left" and says "How I got this: Budget, …". **Pass**, phone and desktop.
- WHEN he asks "How much are these?" on Transactions searched for "uber" in December THEN the answer said $…
  (right) but read Search, not the page: the model searched the page's word again, which would miss a category or
  Expenses filter. **Fixed**: the page part of Coin's instructions says "these" means the rows on his page, read with
  page_rows. Re-run: **Pass**, phone and desktop, "How I got this: Transactions".
- WHEN he asks "How much did I spend on Eating out in November?" on a phone THEN once "How I got this: Categories,
  November 2026" didn't show in 45 s. Desktop passed in the same run, and the re-run passed on both. **Open**: the
  failure files were cleared by the re-run, so the cause isn't known; the group 6 eval repeats questions to measure
  how often the model drifts.

## Group 4, 2026-12-13

`-g "And in November"`: 2 passed, 24 s. Whole spec after: 19 passed, 4 failed, 1 skipped, 7.2 min.

- WHEN he asks "How much did I spend on Eating out in December?" and then "And in November?" THEN the follow-up
  says "How I got this: Categories, November 2026" and holds the Categories page's November number. **Pass**,
  phone and desktop, against the real model.
- WHEN the whole spec ran right after THEN four first questions (no earlier turns sent) failed: three showed
  "Coin isn't answering right now" and one "The answer was cut off". The local Worker's log ends with four
  "the Workers runtime canceled this request because … your Worker's code had hung". **Open**: not the follow-up
  change (none of them sent earlier turns). Suspect the model: Workers AI gives 10,000 free neurons a day
  (reset 00:00 UTC) and local runs count; the session's log, cut off at 1 MB, already shows 9,159 since then.
  Today's usage not yet read (waiting on William to OK the analytics query). Also to fix: a model that hangs
  should end in Coin's own 20 s timeout and a clean message, not a Worker the runtime kills (group 5, 5.x).

## Group 5, 2026-12-27

- WHEN the day's limit is reached THEN the next question is refused (429, 0.4 s, no model call) and the count stays.
  **Pass** on prod-copy, on a made-up day set one short of the limit and removed after.
- WHEN a model never answers, opens a stream and sends nothing, or stops halfway THEN Coin's own timeout ends it: 503,
  503, and "cut off". **Pass** in a throwaway Worker on the real Workers runtime (a 3 s limit, a fake model).
- WHEN he leaves while Coin is answering THEN the runtime logs "your Worker's code had hung". **Explained**: the rest
  of the answer has no reader. Leaving mid-answer reproduced it in 4 of 5 tries; staying to the end never did, nor did
  225 page reads with 53 of them abandoned. The next page read took 0.4 to 1.0 s, so nothing stays stuck.
- Free neurons: about 42,500 used in this session and every call was answered, so passing the free 10,000 a day is
  billed, not refused. The four failures of 12-13 did not come back; what caused those is still not proven.

## Group 6, 2026-12-27

`scripts/coin_eval.py`; scores in `design.md`. What it found, each **fixed**:

- WHEN he asks "Should I buy a car?" THEN Coin refused it 3 of 3 times. Now it reads budget, bills and the month.
- WHEN an answer compares amounts THEN Coin sometimes subtracted or rounded them itself ("over $3k").
- WHEN no income has a budget THEN Coin said no income was recorded: the budget tool gave a total of $0.
- WHEN Coin copied a total THEN it could leave out the comma, which failed the phone's breakdown test once. Amounts now
  reach the model already written out.

Final runs on the finished code: `npm run test:e2e:coin` 25 passed, 1 skipped, 2.8 min; the watch run 13 passed, 1.9
min; API 932 passed, then the areas changed while it ran again, 207 passed; web 396 passed.
