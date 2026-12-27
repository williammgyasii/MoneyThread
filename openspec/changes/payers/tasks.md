## 1. One name, worked out once

Nothing looks different: every page shows the same names as today, now from one field the API sends. The current
web, API and Playwright tests prove it; the copies of `merchant_name ?? name` are gone.

API:
- [x] 1.1 `payers/naming.shown_name(merchant, bank_text)`: the merchant, or the bank's text when the merchant is
      missing or blank (a SQL expression; tested against the database)
- [x] 1.2 `transactions_store` selects `shown_name`; `SHOWN_NAME` (sort, the Categories sheet's merchants) uses it;
      `TransactionView.shown_name`; `"shown_name"` on the wire
- [x] 1.3 `recurring_store` selects `shown_name` from the stream's merchant and description;
      `RecurringStreamView.shown_name`; `"shown_name"` on the wire; `home/calendar.py` reads it
- [x] 1.4 `test_import_rules.py`: `transactions` and `planning` may read `payers.naming`

Web:
- [x] 1.5 `shown_name` in the transactions and recurring schemas; every page in the design's table reads it
- [x] 1.6 `planning/streams.streamName` and the copies in transactions and `RuleOffer` deleted; `rules.ts` keeps
      `merchant_name` (a rule matches what the bank sent)
- [x] 1.7 The full web suite and `npm run test:e2e` green with no test changed except the fakes' new field

## 2. Same payer?

After a sync, William sees "These might be the same payer: NORTH HARBOR HEA and NORTH HARBOR HEA DES:PAYROLL…" at
the top of any page, clicks **Yes**, and both banks' deposits show as NORTH HARBOR HEA. A No is never asked again.

API:
- [x] 2.1 `payers/cleaning.payer_key(bank_text)`: cut at " DES:", collapse spaces, upper case; his two North Harbor
      texts give one key; Cedarlab's stays itself; a text with no " DES:" is only tidied
- [x] 2.2 Migration 0016: `transactions.payer_key`, `recurring_streams.payer_key`, `payer_answers`
- [x] 2.3 `apply_sync` and `recurring_store.replace_for_bank` write `payer_key` with each row; every other creator
      of a transaction or stream row listed in `design.md` (find-every-writer)
- [x] 2.4 `scripts/fill_payer_keys.py`: a backfill for rows already there; dry run by default, `--apply` writes;
      running it twice writes nothing
- [x] 2.5 `suggesting.load_suggestions`: money-in rows, not filed as a move, whose key has two or more shown names
      and no answer; each with its names
- [x] 2.6 `suggesting.answer` and `forget`; `answers_store`
- [x] 2.7 `naming.shown_name` gains his answer: a key he said Yes to shows as the key; No and no answer show as today
- [x] 2.8 `GET /api/payers`, `PUT /api/payers/{key}` `{same}`, `DELETE /api/payers/{key}`; another reader's key is a
      404
- [x] 2.9 Cleaning checked on his real money-in names on prod-copy, counts only (how many keys, how many suggestions)
      — 12-13: 54 money-in rows under 26 names gave 1 suggestion (North Harbor, 4 spellings); nothing else merged

Web:
- [x] 2.10 `PayerBar` in the app shell: the first suggestion, **Yes**, **No**, and close for now (back on the next
      visit); after an answer, the next one; nothing when there are none
- [x] 2.11 After **Yes**, the transactions and recurring lists load again, so the new name shows at once
- [x] 2.12 **Payers** next to **Rules** on Transactions: a sheet listing waiting suggestions and his answers, each
      answer with **Undo**
- [x] 2.13 Playwright `e2e/payers.e2e.ts`: the bar asks, Yes renames on Transactions and Recurring, No is kept after
      a reload, Undo brings the old names back; the suite leaves his answers as it found them

## 3. The payer everywhere

He searches "north harbor" and finds both banks' deposits; Home's calendar and Recurring show NORTH HARBOR HEA.

- [x] 3.1 Search matches the payer's name too
- [x] 3.2 Home's calendar and Recurring show the payer's name (read from `shown_name`; a test each)
- [x] 3.3 Playwright: search and Recurring after Yes

## Ship

- [x] 4.1 Full API suite (with the database tests), pyright, web tests, tsc, oxlint, build; `test:e2e`; the watch
      run for William
- [x] 4.2 `prod-plan.md`: migration 0016, then the backfill (dry run counts, then `--apply`), then the deploy; the
      checks after; rollback
- [x] 4.3 Coin, when it picks up on `feature/coin`: its tools read `shown_name`; its daily cap's migration is 0018
