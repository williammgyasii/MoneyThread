# weekly-view: browser findings

## 2026-12-12, local stack on prod-copy

`npm run test:e2e:weekly-view`: 10 passed (5 scenarios × phone and desktop), 31 s.

- WHEN December is tagged THEN five week tags show, Dec 1–6 … Dec 28–31. Pass.
- WHEN the rows run by date THEN each loaded week's header matches `/api/transactions/weeks` (in and out). Pass.
- WHEN he picks Dec 1–6 THEN every row returned is dated Dec 1–6 and one header shows; picking again clears it. Pass.
- WHEN sorted by amount THEN no week headers. Pass.
- WHEN a category is opened with December tagged THEN its chart has a bar per week. Pass.
- Look checked by screenshot: the header line sits above each week's first row; the sheet's bars are labelled by week.
