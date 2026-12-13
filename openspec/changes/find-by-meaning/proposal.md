# Find by meaning: the Transactions search understands what I mean

**Story.** As William, I want to type what I'm looking for in my own words ("rides", "coffee", "the dinner with
Ama") in the Transactions search and see the matching rows, so that I don't have to remember how each bank spells
a merchant.

**Acceptance.** On localhost against prod-copy: William opens **Transactions** and types **rides**. Rows whose
names hold "rides" show first, as today. Under them, a **Similar** group shows his Uber and Lyft rows, though
neither name holds the word. He types **coffee** and sees his coffee shops under Similar. He clears the box and
the list is back to normal. Every row shown is his and not deleted.

## Where this sits

The first rung of the AI work (Ask, the Monday report and the agent follow, each using the one before). Ask will
get this search as one of its tools.

## How it works

Once per transaction, when it arrives or its text changes:

1. Its text (bank name, merchant, note) is labelled `title: … | text: …` and sent to **embeddinggemma-2** on
   Workers AI, which returns 768 numbers that stand for its meaning.
2. The numbers go into a **Vectorize** index with the transaction's id and the user's id. No amounts or account
   numbers go to Vectorize.

On each search:

3. The search words are labelled `task: search result | query: …` and embedded the same way.
4. Vectorize returns the nearest ids, **filtered to the reader's user id**.
5. The 20 nearest go to a **judge**: `gpt-oss-120b` reads the search and the 20 texts and names the ones that match.
   The rest are dropped. This takes 3–4 s, so Similar fills in after the letter matches show.
6. Postgres loads those ids, keeping only rows that are the reader's, not deleted, and inside the page's filters.
7. Rows the letter search already found aren't repeated.

Shown in the playground on 12-12 (made-up rows, `MoneyThread-spikes/embeddings`): "rides" found Uber, Lyft and the
MTA subway; "coffee" found Starbucks and Dunkin; a user filter kept another person's Netflix out.

## Cast

- **"rides".** The letter search finds nothing; Similar shows Uber and Lyft.
- **"uber".** The letter search finds every Uber row first; Similar adds Lyft, never a second copy of an Uber row.
- **"the dinner with Ama".** His note on a restaurant row says "birthday meal at Kofi's"; Similar finds it.
- **A note he saved a minute ago.** The letter search finds it at once; Similar finds it after Vectorize catches
  up (about a minute in the playground).
- **"medicine" with no pharmacy rows.** The judge picks none of the 20, so Similar shows nothing rather than his
  Uber rows.
- **The judge replies with something unreadable, or takes too long.** Similar is left out; the letter matches stay.
- **A deleted row.** Vectorize still holds it; Postgres drops it, so it never shows.
- **Workers AI or Vectorize down.** The letter search still answers; Similar is left out with no error page.
- **A Plaid removal.** The row is gone from Postgres; its vector is left behind and ignored, and a cleanup drops it.

## Rules

- **Postgres is the truth.** Vectorize only suggests ids; every row shown is loaded and checked by Postgres.
- **Two locks on whose rows:** the Vectorize filter on user id, then Postgres's own check.
- **The letter search stays** and comes first. Meaning adds rows; it never hides one the letters found.
- A transaction is embedded **only when its text changes**: new from a sync, renamed by Plaid, note saved or
  removed, its category changed, or its category renamed. Delete, restore and page filters don't touch Vectorize.
- Only text goes to the models: no amounts, dates, account numbers or tokens.
- When the AI is down, search still works with letters only.
- Can be switched off. When off, search is the letter search only and nothing is embedded.

## In this change

- **structlog** replaces `platform/logs.py`'s `log()`: levels, and the user and request on every line (William,
  12-12). Each model call logs its model, tokens and time.
- **AI Gateway** in front of the Workers AI calls: logs and a rate limit (William, 12-12). What it logs is decided
  in the design, since a prompt holds transaction names and notes.
- The 185 existing transactions are embedded once.

## Out, for later

- Ask, the Monday report and the agent: their own changes, in that order.
- Searching by amount or date in words ("the big one last week"): Ask's job.
- Hiding the letter search or ranking letters and meaning together in one list.

## Decisions (William, 12-12)

1. **The embedded text is the bank name, merchant, note and his own category's name**, not Plaid's: categories
   are his own and can be custom. So **a category change re-embeds the row**: picking a category, a rule refiling
   rows, renaming a category (every row in it), and a split or merge. Every writer of a row's category, and of a
   category's name, is listed in the design (find every writer).
2. **What drops the near misses:** a chat model as the judge, chosen over a fixed floor and a reranker after the
   spikes below.
3. **The Cloudflare token:** the app's token gets the Vectorize permission, set with the master token.
4. **Two indexes:** one for prod, one for local (dev and prod-copy), so a laptop never writes prod's vectors.
5. **The bank's side of the text:** Plaid's cleaned `merchant_name`, and the counterparty's name only when there's
   no merchant name.

## Questions

- **The score floor.** Spike on 12-12, prod-copy read-only (`MoneyThread-spikes/embeddings/floor.py`): his 186 rows
  embedded as name, merchant, his category and note with embeddinggemma-2; 12 searches scored against Plaid's own
  category code as the answer key (no names printed).
  - **No fixed floor works.** Each search has its own scale: "rides" peaks at 0.70, "paycheck" at 0.80. At 0.66 a
    wrong row still passes in 9 of 12 searches; at 0.72 half the right rows are lost.
  - **A relative floor** (rows within 0.03 of that search's best, at most 10) shows 61 rows, 34 of them right.
  - Strong: rides, groceries, eating out, paycheck, credit card payment, car rental (every right row in the top
    10). Weak: coffee (its one row scored 0.59), streaming, online shopping.
  - The answer key is rough: a "wrong" row by Plaid's code can still be a fair match.
  - **Richer text** (Plaid's counterparties and website added) helped coffee and online shopping, hurt rides; about
    even overall. Kept: the cleaned `merchant_name`, and the first counterparty's name only when there's no merchant
    name. Plaid's `name` is legacy ("use `merchant_name` instead", Plaid Transactions API).
  - **Reranker** (`@cf/baai/bge-reranker-base`, $0.00311/M tokens) on the embeddings' top 20: right rows in the top
    10 went from 46 to 54 (online shopping 2 → 9 of 10). Its scores separate far better: at a floor of **0.05**, 45 of
    57 right rows stay and 5 of 183 wrong ones get through (embeddings alone: about half wrong). A top 50 shortlist
    found coffee and streaming but lost phone and internet; about even.
  - **But it scores rides 0.004–0.018**: ranked first, yet under any useful floor. It doesn't read "UBER *TRIP" as a
    ride. Same for phone and internet bills.
- **Chat model as the judge** (spike 12-12, same top 20, same 12 searches, two runs): `gpt-oss-120b` gets the
  search and the 20 numbered texts and replies with the numbers that match.
  - Kept **55 of 57** right rows in both runs and let **4–7** wrong through. The reranker kept 45 and let 5 through.
  - Rides 4 of 4, groceries 12 of 12, credit card payment 8 of 8. Still weak: phone bill 1 of 2, internet 1 of 2.
  - Most of the wrong picks were in online shopping (Amazon rows Plaid filed under other categories), so the answer
    key may be stricter than a person would be.
  - 3–4 s and about 34 neurons per search (about $0.0004). The reranker takes under a second.
  - It needs room to reason: with a short reply limit, 3 of 12 replies came back empty. `max_tokens: 4000` fixed it.
  - Runs differ a little (picks vary by one or two rows), so the same search can show slightly different results.
- **Decided (William, 12-12): the judge.** Similar loads after the letter matches; an unreadable reply or a slow
  model shows letters only.

## Impact

- API: a new `search` area (embedding text, the Vectorize reach, the merge with the letter search); the sync and
  the note save embed what changed; `platform/workers_ai.py` gains embeddings; structlog in `platform`.
- Cloudflare: a Vectorize index per environment with a `user_id` metadata index; an AI Gateway; the `AI` and
  `VECTORIZE` bindings in `wrangler.jsonc`.
- Web: a **Similar** group in the Transactions list.
- No change to totals, budgets or Home.
