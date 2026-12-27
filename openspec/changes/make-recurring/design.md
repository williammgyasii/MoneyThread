## Context

Plaid's streams are deleted and re-added at every sync (`recurring_store.replace_for_bank`), so his own can't live in
`recurring_streams`. Every reader (Recurring, Home's calendar, Coin) goes through `planning.recurring`, so a mark only
has to become a `RecurringStreamView` there to appear everywhere.

## The tree

```
Make recurring (root: the acceptance in proposal.md)
+-- 1. Mark it        menu, saving, the list, both calendars, stop and bring back
+-- 2. It keeps up    later payments join by name; extras don't; one entry when Plaid spots it too
+-- 3. Coin knows     the recurring tool says what it's for (on feature/coin)
```

## Decisions

- **Worked out when read, not at sync.** A mark stores the start day, how often and the name. Payments and the next
  date come from his transactions each time. Nothing to keep in step, and a pending row that posts under a new id needs
  no handling. The alternative, a table of counted payments filled at each sync, is a second copy that can drift.
- **The name.** `payers.naming.match_name`: the merchant, else the cleaned payer, else the bank's text, lower case. One
  SQL expression, used for rows and for Plaid's streams.
- **Near a due date.** Within 2 days for weekly, 4 for every two weeks and twice a month, 7 for monthly, 15 for yearly.
  Less than half a period, so a payment can't fit two due dates. Due dates step from the last counted payment, so a
  date that drifts a day or two each month is followed.
- **His wins.** A Plaid stream with a mark's name and direction is left out of both lists, even while the mark is
  stopped.
- **Is this row recurring?** The menu compares names with the recurring list, loaded when the menu opens. No new field
  on every transaction.

## Seams

| Piece | Layer | Name and shape |
|---|---|---|
| Table | migration 0017 | `recurring_marks(id, user_id, match_name, direction, frequency, started_on, started_amount, purpose, stopped, cancelled, marked_at)`, unique on user, name, direction |
| Steps | `planning/schedule.py` | `add_months`, `dates_from` (moved from `home/calendar.py`) |
| Policy (pure) | `planning/marks.py` | `counted(mark, payments) -> list[Payment]`; `to_stream(mark, payments) -> RecurringStreamView or None` |
| Store | `planning/marks_store.py` | `save`, `set_stopped`, `remove`, `list_with_payments` |
| Use case | `planning/recurring.py` | `mark(...)`; `load_recurring`, `read_streams`, `read_payments` include marks; `answer` takes a mark's id |
| API | `planning/routes.py` | `POST /api/recurring {transaction_id, frequency, purpose}` -> 201 `{id}`; `DELETE /api/recurring/{id}` for his own; each stream gains `yours`, `purpose` |
| Web | `features/planning/MakeRecurring.tsx`, `RowMenu` | the form; the menu's **Make recurring** / **Stop recurring** |

## Writers of a mark

`POST /api/recurring` creates or changes it; `PUT /api/recurring/{id}/answer` stops it or brings it back;
`DELETE /api/recurring/{id}` forgets it. Nothing else, the sync included.

## Risks

- A payment with no merchant whose bank text carries a new number each time won't match the next one. Plaid's merchant
  covers most card payments.
- A merchant that renames itself looks late. He can mark the new name.
- If he stops paying and says nothing, it stays on the calendars as late, then upcoming, until he stops it.
