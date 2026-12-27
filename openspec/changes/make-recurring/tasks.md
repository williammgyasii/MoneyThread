## 1. Mark it

He opens ⋯ on Learnhub, clicks **Make recurring**, and sees it on Recurring and the calendars.

API:
- [x] 1.1 `planning/schedule.py`: the date steps move out of `home/calendar.py`; its tests stay green
- [x] 1.2 `marks.to_stream`: one payment gives its amount, how often, the next date and what it's for
- [x] 1.3 Migration 0017 and `marks_store`: save, change, stop, list; another reader's row is refused
- [x] 1.4 `load_recurring` and the calendar include marks, transfers too; the monthly totals count them
- [x] 1.5 `POST /api/recurring`; `answer` stops a mark or brings it back; `yours` and `purpose` on the wire

Web:
- [x] 1.6 ⋯ **Make recurring** opens how often (Monthly first) and what's it for (the row's note first); saving updates Recurring
- [x] 1.7 ⋯ says **Stop recurring** for a name already on Recurring
- [x] 1.8 Recurring's day shows what it's for

## 2. It keeps up

- [x] 2.1 `marks.counted`: near a due date counts whatever the amount; a mid-month extra doesn't; a missed month doesn't break the next
- [x] 2.2 Plaid's stream with the same name and direction is left out, and isn't asked about
- [x] 2.3 **Related transactions** lists every payment with the name
- [x] 2.5 **Remove** in Hidden forgets a mark made by mistake
- [x] 2.4 Playwright `e2e/make-recurring.e2e.ts`; the run leaves his marks as it found them

## 3. Coin knows

- [x] 3.1 On `feature/coin`: the recurring tool passes on what it's for, and reads `shown_name`

## Ship

- [x] 4.1 Full API suite with the database tests, pyright, web tests, lint, build; the browser suite; the watch run
- [x] 4.2 `prod-plan.md` and `browser-findings.md`
