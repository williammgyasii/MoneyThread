# find-by-meaning: browser findings

## 2026-12-12, local stack on prod-copy, `e2e/find-by-meaning.e2e.ts` (desktop)

| Run | Result | Time |
|---|---|---|
| `npm run test:e2e:find-by-meaning` (first) | 3 passed, 1 failed | 1.3 min |
| the note test alone, after the fix | 1 passed | 18.6 s |
| `npm run test:e2e:find-by-meaning` | 4 passed | 31.1 s |
| `npm run test:e2e:find-by-meaning:watch` | 4 passed | 34.7 s |

- WHEN he searches "rides" THEN a Similar group shows an Uber row the letters missed. Pass.
- WHEN he searches "uber" THEN Uber is in the table and not again under Similar. Pass.
- WHEN Similar's request fails THEN the letter matches still show and no error appears. Pass.
- WHEN the note "birthday meal at Kofi's" is saved on a row THEN "birthday dinner" finds it under Similar. Fixed: the
  first run searched "dinner with Ama" and the judge turned the row down, rightly (the note names Kofi). The test now
  picks a row the search didn't find before, away from food, so finding it is the note's doing. The note is taken
  off in `afterAll`; checked after: no row carries it.

## To discuss

- WHEN a search has no letter matches but has similar rows THEN the table still says "No transactions match
  “rides”." above the Similar group. True of the letters, but it reads oddly next to four rows. Wording left as is.
- Assertions don't see layout: Similar's headers are plain labels (no sort arrows), and the columns follow the
  Columns menu like the table's. Not checked by eye in a phone width (the spec runs desktop only).
