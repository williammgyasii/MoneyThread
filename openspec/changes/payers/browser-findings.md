# Payers: browser findings

Local stack on prod-copy, `npm run test:e2e:payers`.

| Date | Run | Result |
|---|---|---|
| 2026-12-27 | phone and desktop, headless | 10 passed |
| 2026-12-27 | desktop, watch run | 5 passed, 53 s |

- WHEN a payer shows under two names THEN the bar asks on every page, and Not now closes it until the app opens again: pass
- WHEN he says No THEN the names stay apart and the sheet keeps his answer: pass
- WHEN the sheet lists a long bank name THEN nothing reaches past its edge: pass
- WHEN he presses Undo THEN the payer waits for him again: pass
- WHEN he says Yes THEN every spelling shows as one name on Transactions, in search and on Recurring: pass

His own answers were put back after each run (checked in `afterAll`).
