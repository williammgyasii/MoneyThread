# Payers: design

## The tree

```
Payers (root: the acceptance in proposal.md)
+-- 1. One name, worked out once   the API sends each row's and each stream's name; the copies go; nothing looks different
+-- 2. Same payer?                 cleaned names on money in; a suggestion; the bar on every page; Yes and No kept
+-- 3. The payer everywhere        Transactions, search, Recurring, Home calendar and Coin show the payer's name
```

## Every reader of "the name to show" (find-every-writer, 12-13)

Searched `merchant_name` in `apps/api/src` and `apps/web/src`, and Coin's tools on `feature/coin`.

| Where | What it does today | In this change |
|---|---|---|
| API `transactions_store.SHOWN_NAME` | sort by name; group the Categories sheet's merchants | reads the one name (group 1) |
| API `home/calendar.py` | a recurring stream's name on Home | reads the one name (group 1) |
| API `planning/routes.py`, `transactions/routes.py` | send `merchant_name` and the bank text | also send `shown_name` (group 1) |
| Web `TransactionsTable` (2), `TransactionRow`, `TransactionSheet`, `RowMenu`, `TransactionsPage` (2), `FilteredRows` (3), `RuleOffer` | `merchant_name ?? name` | read `shown_name`; the copies go (group 1) |
| Web `planning/streams.streamName` (used by `RecurringQuestion`, `StreamPaymentsSheet`, `RecurringHidden`) | `merchant_name ?? description` | reads `shown_name`; `streamName` goes (group 1) |
| Coin `tools/rows.py` (2), `tools/recurring_bills.py` (on `feature/coin`) | `merchant_name or name` | read the one name when the branches meet |
| API `categories/filing.py`, web `categories/rules.ts` | a rule matches the merchant or the bank's text | **stays**: a rule matches what the bank sent |
| API `meaning/embeddings_store.py` | the text embedded for "find by meaning" | **stays**: meaning reads what the bank sent |
| API `transactions_store` search (`icontains`) | search matches the merchant and the bank's text | **stays** (group 3 adds the payer's name to it) |
| API `banks/syncing.py`, `planning/recurring.py` | write what Plaid sent | **stays**: nothing the bank sent is changed |

`merchant_name` stays in both responses: `rules.ts` reads it to draft a rule from a row.

## Seams (for William)

**Group 1: one name.** The rule lives once, in SQL, because the database sorts and groups by it:

| Piece | Layer | Name and shape |
|---|---|---|
| The name, as SQL | `payers/naming.py` (new area) | `shown_name(merchant, bank_text) -> ColumnElement[str]`: today `coalesce(nullif(trim(merchant), ''), bank_text)` |
| Rows and streams carry it | `transactions_store`, `recurring_store` | each select adds `shown_name(...)` labelled `shown_name`; `SHOWN_NAME` becomes `func.lower(shown_name(...))` |
| On the views | `TransactionView`, `RecurringStreamView` | `shown_name: str` |
| On the wire | both routes | `"shown_name"` |

**Group 2: same payer?**

| Piece | Layer | Name and shape |
|---|---|---|
| Cleaning (pure) | `payers/cleaning.py` | `payer_key(bank_text) -> str`: cut at `" DES:"`, collapse spaces, upper case; "NORTH HARBOR HEA DES:PAYROLL…" → "NORTH HARBOR HEA" |
| The key on each row | migration 0016; `banks/sync_store.apply_sync`, `recurring_store.replace_for_bank` | `transactions.payer_key`, `recurring_streams.payer_key`, written with the row; a backfill for rows already there |
| His answers | migration 0016; `payers/answers_store.py` | `payer_answers(user_id, payer_key, same bool, answered_at)`, one per key |
| Suggestions (read) | `payers/suggesting.py` | `load_suggestions(database, user) -> list[Suggestion(payer_key, names)]`: money-in rows, not filed as a move, whose key has two or more shown names and no answer |
| Answering | `payers/suggesting.py` | `answer(database, user, payer_key, same: bool)`; `forget(database, user, payer_key)` for the sheet's undo |
| The name, with payers | `payers/naming.py` | `shown_name` gains the answer: `case(same → payer_key, else merchant or bank text)` |
| API | `payers/routes.py` | `GET /api/payers` (suggestions, answers), `PUT /api/payers/{key}` `{same}`, `DELETE /api/payers/{key}` |
| Web | `features/payers` | `PayerBar` in the app shell (first suggestion; **Yes**, **No**, close for now); `PayersSheet` from a **Payers** button on Transactions |

Why a key and not a payers table: a new spelling that cleans to a key he said Yes to joins on its own (William,
12-13), so the key is the payer. Renaming later adds a name to the answer row.

**Group 3** only reads: search adds the payer's name; Recurring, Home and Coin already read `shown_name`.

Migration 0016 is this change's: Coin's daily cap (task 5.8, unbuilt on `feature/coin`) planned 0016 and moves
to 0018 when Coin picks up.

## As built (12-13)

What grew on the seams above while building, none of it a new layer:

- `shown_name(merchant, bank_text, payer_key, user_id)`: the answer is a correlated `exists` on `payer_answers` for
  the row's owner, so every select that names a row passes its key and `bank_links.user_id`.
- `payers/payers_store.py` holds the two reads and writes on rows: `names_by_key` (the suggestion query) and
  `fill_missing_keys` (the backfill). `suggesting.load_answers` feeds the sheet's "Your answers".
- `test_import_rules.py`: `SHARED_EXPRESSIONS` lets any store import `payers.cleaning` and `payers.naming`, the two
  pure pieces; `payers_store` may read `transactions_store`'s filters (not deleted, not a move).
- `top_merchants` names rows in a subquery and groups outside it: Postgres can't group by an expression holding a
  subquery.
- The web says two names and counts the rest ("A, B and 2 more"): each payroll deposit spells its ids its own way,
  so North Harbor has four names on prod-copy.
- An answer and an Undo change the payers list in the browser at once (RTK Query's optimistic update) and put it
  back if the save fails. The local Worker took over 5 seconds to reload the four lists an answer touches, and the
  bar sat there meanwhile. Each payer's buttons have their own save state, so he can answer the next one at once.
- The Payers sheet shows it is loading, says so when it can't load, and its column shrinks to the sheet
  (`grid-cols-1`), so an 87-character bank name wraps instead of pushing **Undo** off screen.

**Find every writer of `payer_key`:** writers are `apply_sync` (each upserted transaction, on insert and on
conflict), `replace_for_bank` (each stream) and `scripts/fill_payer_keys.py` (rows with none). The only creators of
transaction and stream rows are those two stores and the test builders. All obey. A row from before 0016 has no key
until the backfill, and shows as it does today.

## Risks

- **A key too short merges too much** ("FIRST" from a name starting "FIRST DES:…"): a suggestion only, he can say
  No. The eval of cleaning runs on his real money-in names (counts only) before group 2 ships.
- **The backfill** writes `payer_key` on every row on prod: a numbered step in `prod-plan.md`, after the migration
  and before the API that reads it.
- **SQL and Python drift**: cleaning is Python only (at write time); naming is SQL only (at read time). Neither has a
  second copy.
