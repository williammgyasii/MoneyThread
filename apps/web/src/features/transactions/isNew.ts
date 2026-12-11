import type { Transaction } from './schemas'

const NEW_FOR_MS = 24 * 60 * 60 * 1000

/** Whether MoneyThread first stored the row under 24 hours ago. Never true for rows stored before first_seen_at
 * was kept. */
export function isNew({ first_seen_at }: Pick<Transaction, 'first_seen_at'>, now: Date = new Date()): boolean {
  return first_seen_at !== null && now.getTime() - Date.parse(first_seen_at) < NEW_FOR_MS
}
