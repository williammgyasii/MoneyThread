# Browser findings: data-freshness

Spec: `apps/web/e2e/data-freshness.e2e.ts`, against the local stack on prod-copy. Opening Transactions records a
visit (as any visit does); nothing else is written. The transactions suite ran alongside it each time.

## 2026-12-05, groups 1–5

- Headless (`npm run test:e2e:data-freshness` with the transactions suite): 36 passed, 4 skipped (desktop-only or
  phone-only cases), 2.3 min.
- Watch (`npm run test:e2e:data-freshness:watch`): 4 passed, 15 s.
- Screenshots: `e2e/results/freshness-new-*.png`, `freshness-sheet-*.png`, `freshness-accounts-*.png`.
- The New-tag case changes the API's answers in the browser (a visit a day ago, the newest row first seen just now):
  nothing on prod-copy was first seen after a visit yet. The marker and the visit calls themselves run for real.

Findings:

- WHEN Transactions opened THEN the list sometimes took over 5 s and the spec timed out: the local Worker answers
  one request at a time (six `seen` calls at once took 0.34 s to 2.1 s), and the new visit calls were served ahead
  of the list. Fixed: the visit is read and recorded only after the first page arrives (unit tested). (fixed)
- WHEN a row is New on a phone THEN the tag squeezed a short name to one letter ("U…"). Fixed: on a phone, New moves
  under the name like Pending ("New · Transport"). (fixed; seen in the screenshot, not asserted)
- WHEN merchants' logos load during the full run THEN once in two runs one of Plaid's CDN pictures took longer than
  5 s; alone it passed 6 of 6. Not loosened. (to discuss: Plaid's CDN speed, not this change)
- Assertions don't see layout: the badge, the New tag and the "Plaid checked" lines were checked in the screenshots.

## 2026-12-05, after history-start (132 rows)

- Headless, both suites: 34 passed, 2 failed, 4 skipped, 2.3 min. The two ("click a row … Escape", "money moved
  between your own accounts") timed out waiting 5 s for the first rows; the failure screenshot shows them arrived
  just after. Alone, 12 of 12 passed.
- WHEN the full suite loads Transactions THEN the local Worker answers one request at a time (about 0.4 s each) and
  the page asks for 5 API answers and 7 bank logos, so the list lands near the 5 s limit. Not loosened.
  (to discuss: serve bank logos with a long cache, or run the local Worker so it answers in parallel)
