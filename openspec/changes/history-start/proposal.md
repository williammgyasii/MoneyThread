# History starts on a day

**Story.** As William, I want MoneyThread to keep only transactions from Nov 23, 2026 on, so that what it shows and
advises from is the way I manage money now (a second job, actively managing from that day), not the year before.

**Acceptance.** With `history_starts_on = 2026-11-23`, a sync leaves no row posted before Nov 23 and keeps every row
from it on; a full re-walk of Plaid's history brings none of the old ones back.

## Cast

- **First Refresh after the date is set.** Prod-copy holds 4,113 rows back to May 20, 2025; after it, 132, the oldest
  Nov 23.
- **Plaid re-sends old rows.** A sync-version bump walks the whole history again; rows before Nov 23 are skipped.
- **A row straddles the day.** Authorized Nov 22, posted Nov 23: it stays (the posted date decides).
- **Another bank of the same reader.** Each sync clears only its own bank's accounts; the next bank's sync clears its own.
- **No date set.** Everything is kept, as before.

## Rules

- The posted `date` decides; the day itself is kept.
- The date is data on the user (`users.history_starts_on`), not code. Null keeps everything.
- Plaid can't be asked to start later on an Item it already holds (`days_requested` is fixed at link), so the cutoff
  lives in our sync.

## Questions

None. Decided 12-05: delete rather than hide; posted date; on the user row.
