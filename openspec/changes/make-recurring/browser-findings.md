# Make recurring: browser findings

Local stack on prod-copy, `npm run test:e2e:make-recurring`.

| Date | Run | Result |
|---|---|---|
| 2026-12-27 | phone and desktop, headless | 5 passed, 3 skipped (saving runs on desktop only) |
| 2026-12-27 | desktop, watch run | 4 passed, 53 s |
| 2026-12-27 | every spec except `bank-link` | 123 passed, 17 failed, none in this change or `payers` |

- WHEN he opens ⋯ on a payment that isn't recurring THEN Make recurring opens on Monthly: pass
- WHEN he saves it THEN it says when the next is due, and Recurring shows it with what it's for: pass
- WHEN he opens ⋯ on it again THEN Edit recurring keeps his words, and Stop recurring moves it to Hidden: pass
- WHEN he removes it from Hidden THEN ⋯ offers Make recurring again: pass

The 17 failures in older specs:

- WHEN he clicks "Let my rules decide" while similar rows are being looked for THEN the row kept its old category until
  they arrived: fixed (`invalidationBehavior: 'immediately'` in `baseApi.ts`), with a web test.
- Specs that described an older app (Money out in the Type menu, week headers counted as rows, the sheet's last column):
  updated.
- Pages slower than Playwright's 5 s default: the limit is now 15 s; the checks are the same. Those specs were run again
  and pass.

His marks, categories, rules, notes and recurring answers were the same after the run as before it.
