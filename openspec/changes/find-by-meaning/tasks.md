## 1. One search, end to end

He types "rides" on Transactions and, under the letter matches (none), a "Similar" group shows his Uber and Lyft rows.

Setup:
- [x] 1.1 Index `moneythread-transactions-local` (768, cosine) and its `user_id` metadata index; `AI` and `VECTORIZE`
      bindings in `wrangler.jsonc` (remote in `dev` and `prodcopy`); settings `AI_SEARCH_ENABLED`, `VECTORIZE_INDEX`

API:
- [x] 1.2 Migration 0014 `transaction_embeddings` (design: no foreign key, key on row and index)
- [x] 1.3 `platform/workers_ai.py` `embed`: texts in, one vector each out, in order; `tests/ai_fakes.py` `FakeModel`
- [x] 1.4 `platform/vectorize.py` `upsert` and `nearest` (filtered to the user id); `FakeIndex`
- [x] 1.5 `wording.document` and `wording.query`: the two prefixes the spike used
- [x] 1.6 `embeddings_store.stale_rows`: a row never embedded is stale; its text is name; merchant (or the
      counterparty when there's no merchant); category name; note, blanks left out
- [x] 1.7 `stale_rows`: a row embedded with the same text isn't; a changed note, a renamed category or a new merchant
      name makes it stale again
- [x] 1.8 `stale_rows`: an entry for another index doesn't count (the prod-copy trap); another reader's rows never come
- [x] 1.9 `catch_up`: embeds stale rows 50 to a call, upserts with `user_id`, then saves their md5; at most 200 a run
- [x] 1.10 `catch_up`: when the upsert fails, no md5 is saved, so the next run tries them again
- [x] 1.11 `wording.judge_messages` and `wording.picked`: `[1, 3]` → rows 1 and 3; numbers out of range dropped;
      text around the list ignored
- [x] 1.12 `workers_ai.chat` with `max_tokens` (the spike's 4000)
- [x] 1.13 `transactions/listing.load_by_ids`: only his, not deleted, inside the page's filters, minus the letter
      matches, in the order asked
- [x] 1.14 `find_similar`: search → 20 nearest → rows → judge → the rows it picked, in its order
- [x] 1.15 `GET /api/transactions/similar` with the page's parameters; runs a catch-up first for now (group 2 moves it)

Web:
- [x] 1.16 Schema and `useSimilarTransactions` (only when there's a search; same filters as the table)
- [x] 1.17 `SimilarRows`: the "Similar" heading and its rows, same row look as the table; "Looking for similar…"
      while it waits; nothing when empty
- [x] 1.18 Playwright (desktop, prod-copy): "rides" shows Similar with an Uber row; "uber" shows Uber in the table
      and not again in Similar

Root: on localhost against prod-copy, the 185 rows embedded by the first catch-up, "rides" shows Uber and Lyft.
Done 12-12: 203 rows embedded (200 + 4 over two runs, one row twice); "rides" → 4 Uber rows, none wrong, 3.8 s.
The copy has no Lyft rows, so Uber alone is the right answer.

## 2. Stays fresh

- [x] 2.1 Middleware: after a successful non-GET under `/api`, catch up that reader; a GET never does; a failed
      catch-up doesn't fail the save
- [x] 2.2 Catch-up after a webhook's sync and after the cron's, for every reader
- [x] 2.3 Remove the catch-up from `GET /similar` (1.15)
- [x] 2.4 `embeddings_store.left_behind` and `forget`; `vectorize.delete`; catch-up drops vectors of removed rows,
      vector first, then the entry
- [x] 2.5 Try `ctx.waitUntil` from a FastAPI request on the Worker; if it works, the middleware runs catch-up after
      the response (decision 2), else it stays inside and this is noted in the design. Done: a Starlette
      `BackgroundTask` on the response, which the Worker keeps alive (the webhook route's way), not `waitUntil`
- [x] 2.6 Playwright (desktop): save the note "birthday meal at Kofi's" on a row; "birthday dinner" finds
      it under Similar (with the wait Vectorize needs); the note is removed in `afterAll`. Changed in the build: a row
      the search didn't find before (not food), and "birthday dinner", not "dinner with Ama" (the judge rightly
      turns down a dinner with someone else)

## 3. Safety rails

- [x] 3.1 Embedding call fails → `{"rows": []}`; the letter matches are unaffected
- [x] 3.2 Vectorize fails → `{"rows": []}`
- [x] 3.3 Judge fails, times out (10 s), or replies with no readable list → `{"rows": []}`
- [x] 3.4 Judge picks none ("medicine") → `{"rows": []}`
- [x] 3.5 Search under 3 letters → no model calls, `{"rows": []}`
- [x] 3.6 Switch off → `GET /similar` 404, no catch-up anywhere, and the page shows no Similar group
- [x] 3.7 Playwright (desktop): Similar's request fails (overridden in the browser) → the letter matches still show,
      no error

## 4. Logs and the gateway

- [x] 4.1 Check: structlog loads on the Worker (Pyodide). If not, `log()` gains a level and bound fields itself.
      William, 12-12: no structlog; `log()` gains `level`, `request_fields` and `bind`
- [x] 4.2 `log()` callers move to structlog; same event names and fields; the reader and request bound per request.
      Built on `log()`: failures say `warning` or `error`; `cf-ray` and the reader's id on every line in a request
- [x] 4.3 Each model call logs `ai_call`: model, tokens, seconds, outcome; never the text
- [x] 4.4 Catch-up logs `embeddings_caught_up` (embedded, dropped, seconds)
- [x] 4.5 Check: `AI.run`'s `gateway` option from Python. If it passes, a gateway with log collection off and a rate
      limit; if not, noted in the design and left for later.
      Built: `infra/ai_gateway.tf` (planned, 2 to add) and `AI_GATEWAY` → `{gateway: {id, collectLog: false}}`.
      Applied 12-12 (William): 2 added. Dev and prod-copy use `moneythread-local`; two searches showed in its
      analytics (2 embedding calls, 2 judge calls) with 0 prompt logs stored

## 5. Ship

- [x] 5.1 `prod-plan.md`: prod index and its metadata index, the bindings, `AI_SEARCH_ENABLED`, migration 0014, the
      first catch-up (185 rows) and how to check it, rollback
- [x] 5.2 ask-money's daily-cap table becomes migration 0015
