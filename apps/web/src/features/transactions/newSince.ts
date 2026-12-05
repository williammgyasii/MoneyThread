import type { Transaction } from './schemas'

/** Whether MoneyThread first saw the row after the reader's last visit. Never true on a first visit, or for rows
 * stored before first_seen_at was kept. */
export function isNewSince({ first_seen_at }: Pick<Transaction, 'first_seen_at'>, lastVisit: string | null): boolean {
  return first_seen_at !== null && lastVisit !== null && Date.parse(first_seen_at) > Date.parse(lastVisit)
}
