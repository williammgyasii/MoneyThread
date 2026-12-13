## Context

The spikes (proposal, Questions) settled the search: embed each transaction's text with `embeddinggemma-2`, keep the
vectors in Vectorize filtered by user, take the 20 nearest to the search, and let `gpt-oss-120b` judge which of them
match. What's left is how the app keeps the vectors in step with the rows, and where each piece lives.

## The tree

```
Find by meaning (root: the acceptance in proposal.md, "rides" shows Uber and Lyft under Similar)
├── 1. One search, end to end    the table, catch-up for every row, GET /similar with the judge, the Similar group
├── 2. Stays fresh               catch-up after each write, after a webhook's sync and the cron; removed rows leave
├── 3. Safety rails              model or index down, slow or unreadable judge, short search, the switch
└── 4. Logs and the gateway      structlog for every line, each model call logged, AI Gateway with a rate limit
```

Group 1 is the walking skeleton: by its end William types "rides" on localhost and sees the Similar group. The
185 rows get their vectors from the same catch-up that later keeps them fresh, so there's no separate backfill.

## Folders

```
apps/api/src/moneythread/
├── platform/
│   ├── workers_ai.py           the one reach to env.AI: embed(texts) and chat(messages)
│   └── vectorize.py            the one reach to env.VECTORIZE: upsert, query, delete
├── meaning/
│   ├── models.py               StaleRow, Similar (what the page gets)
│   ├── wording.py              pure: the document and query prefixes, the judge's messages, reading its reply
│   ├── embeddings_store.py     stale rows, left-behind vectors, what was embedded
│   ├── catching_up.py          the use case: embed what changed, drop what's gone
│   ├── finding.py              the use case: search -> 20 nearest -> judge -> rows
│   └── routes.py               GET /api/transactions/similar
└── migrations/versions/0014_transaction_embeddings.py

apps/api/tests/
├── ai_fakes.py                 FakeModel (embed, chat) and FakeIndex, record what they were sent
└── meaning/
    ├── test_wording.py         pure
    ├── test_embeddings_store.py  against the test database
    ├── test_catching_up.py     with the fakes
    ├── test_finding.py         with the fakes
    └── test_routes.py

apps/web/src/features/transactions/
├── SimilarRows.tsx             the "Similar" group under the letter matches
└── api.ts, schemas.ts          useSimilarTransactions, its Zod schema
```

`workers_ai.py` is the same file ask-money planned. This change builds it first with `embed` and `chat`; ask-money
then reuses `chat` as is.

## How the vectors keep up: one check, not a hook per writer

Find every writer first. What we embed is the row's name, merchant (or counterparty), note and category name. In
the code today:

| What changes the text | Where | Runs from |
|---|---|---|
| New row, or Plaid renames one (name, merchant, counterparties) | `sync_store._upsert_transactions` | a sync: Refresh, a webhook, the 11:00 cron |
| Note saved or removed | `transactions_store.save_note` | `PUT /api/transactions/{id}/note` |
| Note carried over from a pending row | `sync_store._carry_over_from_pending` | a sync |
| Category picked, or handed back | `transactions_store.pick_category`, then `refile` | `PUT …/category` |
| Category from rules or Plaid | `transactions_store.save_filings` via `refile` | a sync, picking, 4 rule changes, `scripts/file_categories.py`, `scripts/split_rent_and_giving.py` |
| Category carried over from a pending row | `sync_store._carry_over_from_pending` | a sync |
| Category renamed (every row in it) | `categories_store.change_category` | `PATCH /api/categories/{id}`, `scripts/split_rent_and_giving.py` |
| Category deleted | `ondelete SET NULL` | only when no row is in it, so no row changes |
| Row removed by Plaid or by the history start | `sync_store.apply_sync` deletes | a sync |
| Row deleted or restored by William | `save_deleted` | doesn't change the text; Postgres hides it |

That's eight writers across a dozen callers, and two scripts that run outside the Worker. Calling "re-embed" from
each is the trap the find-every-writer rule warns about: the next writer forgets.

So no writer calls anything. A new table remembers **what text each row was embedded with**:

```
transaction_embeddings
  transaction_id  uuid      no foreign key, so a removed row's entry stays until its vector is dropped
  index_name      text      which Vectorize index holds it
  user_id         uuid
  text_md5        text      md5 of the text that was embedded
  embedded_at     timestamptz
  primary key (transaction_id, index_name)
```

**Catch-up** asks Postgres one question: which of the reader's rows have no entry for this index, or an entry whose
`text_md5` differs from the md5 of the row's text now? The text is built in that one SQL query (name, merchant or
counterparty, note, category name joined by "; "), so there's one definition of the text and every writer, today's
and tomorrow's, is covered by it. Then catch-up:

1. Embeds those rows, 50 per call, labelled `title: … | text: …`.
2. Upserts them to Vectorize with `{user_id}` metadata.
3. Only then saves their `text_md5`. If step 1 or 2 fails, nothing is saved and the next catch-up tries again.
4. Finds entries whose row is gone, deletes those ids from Vectorize (`deleteByIds`), then the entries.

**`index_name` in the key** fixes a trap: prod-copy is a copy of prod's database, so it would arrive saying every
row is embedded, but in prod's index, not the local one. With the index in the key, prod-copy's rows count as not
embedded for `moneythread-transactions-local`, and the first catch-up fills it.

**When catch-up runs**, all in one place each:

- After any API request that writes (a non-GET under `/api` that succeeded), for that reader. One middleware.
- After a webhook's sync, and after the cron's sync, for every reader.
- Changes from the two scripts are picked up by the next of those.

The first catch-up on a new index embeds all 185 rows: 4 calls, about 2 s, once.

## One search, in calls

1. William types "rides". The page's search box already waits for a pause (`TransactionSearch.tsx`); the letter
   matches load from `GET /api/transactions` as today.
2. The page also calls `GET /api/transactions/similar?q=rides` with the same filters (month, account, category…).
3. `finding` embeds `task: search result | query: rides` (one call, about 0.3 s).
4. Vectorize returns the 20 nearest ids, filtered to William's user id.
5. Postgres loads those 20 rows, keeping only his, not deleted, inside the page's filters, and **not already found by
   the letter search** (the same `icontains` test, turned around). Usually fewer than 20 are left.
6. `gpt-oss-120b` gets the search and those rows' texts, numbered, and replies with the numbers that match
   (`[1, 3, 4, 7]`), 3–4 s.
7. The page shows those rows under a "Similar" heading, in the order the judge listed them.

Two model calls per search (one embed, one judge) and two database reads. Only text goes to the models.

## Seams

| Piece | Layer | Name and shape |
|---|---|---|
| Model connection | `platform/workers_ai.py` | `class WorkersAi(binding)`: `async embed(texts) -> list[list[float]]`, `async chat(model, messages, *, max_tokens) -> dict`; raises `ModelUnavailable` on an error or after a time limit |
| Index connection | `platform/vectorize.py` | `class VectorIndex(binding, name)`: `async upsert(vectors)`, `async nearest(vector, user_id, top) -> list[UUID]`, `async delete(ids)`; raises `IndexUnavailable` |
| Fakes | `tests/ai_fakes.py` | `FakeModel` (embeds by a lookup table, chats from a script), `FakeIndex` (an in-memory dict with cosine), both record what they got |
| Wording (pure) | `meaning/wording.py` | `document(title, text) -> str`; `query(search) -> str`; `judge_messages(search, texts) -> list[dict]`; `picked(reply, count) -> list[int] \| None`, `None` when the reply isn't a readable list |
| Store | `meaning/embeddings_store.py` | `stale_rows(connection, user_id \| None, index_name, limit) -> list[StaleRow]`; `left_behind(connection, index_name) -> list[UUID]`; `save_embedded(connection, rows, index_name)`; `forget(connection, ids, index_name)` |
| Use case | `meaning/catching_up.py` | `async catch_up(database, model, index, user_id \| None) -> int` (rows embedded), at most 200 a run |
| Use case | `meaning/finding.py` | `async find_similar(database, model, index, user, query) -> list[TransactionView]` |
| Rows by id | `transactions/listing.py` | `load_by_ids(database, user, query, ids) -> list[TransactionView]`: the page's filters, minus the letter matches; the one new function the meaning area calls in another area |
| Route | `meaning/routes.py` | `GET /api/transactions/similar` with the page's query parameters → `{"rows": [...]}`; 404 when off; `{"rows": []}` when a model or the index is down |
| Settings | `config.py` | `ai_search_enabled` (`AI_SEARCH_ENABLED=1`), `vectorize_index` (the index name), `ai_model` shared with ask-money |
| Web | `features/transactions/` | `SimilarRows` under the table's rows when there's a search; hidden while empty; a quiet "Looking for similar…" for the 3–4 s |

`test_import_rules.py` gains `meaning -> transactions.listing`: meaning reads the transactions area through its use
case, never its store.

## Bindings and indexes

| Env | Vectorize index | AI |
|---|---|---|
| Prod (top of `wrangler.jsonc`) | `moneythread-transactions` | the `AI` binding |
| `dev` and `prodcopy` (local) | `moneythread-transactions-local`, `"remote": true` | `"remote": true`, every local call billed |

Both indexes: 768 dimensions, cosine, a metadata index on `user_id` made before the first insert (it can't be added
after vectors exist). Dev's and prod-copy's rows share the local index; their ids never collide, and Postgres decides
whose rows show.

## Logs and the gateway (group 4)

- **structlog** replaces `log()`: the same JSON lines Workers Logs already indexes, plus a level, and the reader and
  request bound once per request. Whether structlog loads on a Python Worker (Pyodide) is unverified: a 10-minute
  check opens group 4, and if it fails, `log()` grows a level and bound fields itself.
- **Each model call** logs `ai_call` with the model, tokens in and out, seconds and outcome. Never the text.
- **AI Gateway** in front of both models, for its dashboard and a rate limit. Its logs would store the prompt, which
  holds his transaction names and notes, so its log collection is turned off; our own `ai_call` lines count the
  calls. Whether `AI.run`'s `gateway` option passes through from Python is unverified; checked in the same group.

## Decisions (William, 12-12: all four as recommended)

1. **Catch-up by fingerprint** (above), over a re-embed call in each of the eight writers. Recommended: it covers
   writers we haven't written yet, and a failure heals itself on the next run. It costs one extra query after each
   write and a small table.
2. **Catch-up runs inside the write's request**, adding about 0.3 s to a note save when something changed. Running it
   after the response (`ctx.waitUntil`) would hide that, but whether FastAPI on a Python Worker can reach it is
   unverified. Recommended: inside for now; try `waitUntil` in group 2 and switch if it works.
3. **No cache for the judge.** The plan had one (same search, same rows, one day). Cut: about 290 searches a day fit
   the free allowance, a cache needs somewhere to live (a table or KV) and a rule for when it's stale. Add it if the
   logs show repeats.
4. **The order inside Similar is the judge's**, not by similarity score. The paper on judges warns they favour the
   top of a list (position bias); we send the rows nearest first, so the two orders mostly agree anyway.

## As built (12-12): where the build differs from the plan

- **Decision 2 resolved: catch-up runs after the response.** The middleware hangs a Starlette `BackgroundTask` on the
  response; the Worker keeps the request alive until it finishes, the way the webhook route already ran its sync.
  `ctx.waitUntil` wasn't needed. A save no longer waits for embedding.
- **`meaning/ports.py`**: `Model` and `Index` Protocols, so `catch_up` and `find_similar` take the real accessors or
  the fakes in `tests/ai_fakes.py` (written with 1.3–1.4, not at the end).
- **The judge model is a constant** in `finding.py` (`JUDGE_MODEL`), not a setting: a new model needs the spike again.
- **`transactions/routes.page_query`** was pulled out of `get_transactions`, so `/similar` reads the same parameters
  through `Depends(page_query)` instead of a copy.
- **No randomness at import.** The Workers runtime refuses it while the Worker starts, and an anonymous SQLAlchemy
  alias asks for it (`os.urandom` names it). The counterparty subquery is built per query; a test imports the app
  with randomness switched off.
- **`catch_up` returns `CaughtUp(embedded, dropped)`**, which `embeddings_caught_up` logs with the seconds.
- **Two catch-ups can overlap** (two saves close together). Both may embed the same row; the upsert and the md5 save
  are idempotent, so the cost is one extra embedding, not wrong data. Seen once on the first run (200 + 4 for 203).
- **No structlog (William, 12-12).** `log()` gained a `level`, and `request_fields` / `bind` put the request's
  `cf-ray` id and the reader's id on every line in a request. What runs after the request (catch-up) names the
  reader on its own line, since the request's fields are gone by then.
- **The gateway (William, 12-12: a named one, logs off).** Two gateways in `infra/ai_gateway.tf`, `moneythread` and
  `moneythread-local`, 120 calls a minute. `AI_GATEWAY` names one, and each call then passes
  `{gateway: {id, collectLog: false}}`. A probe with a gateway that doesn't exist made the call fail, so the option
  reaches the binding; a call through a real one, after the apply, proves the rest.

## Risks / Trade-offs

- The judge isn't repeatable: the same search can show a row more or less. Tests use the fake; the spike's numbers
  (55 of 57) say how the real one does.
- 3–4 s for Similar. The letter matches never wait for it.
- A new embedding model means a new index and a full catch-up (`index_name` makes that a settings change).
- Vectorize takes a few seconds to show a new vector, so a note saved this second turns up in Similar a little later.
- Every local search is two billed calls. Tests never call a real model.
