import { monthTag } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import type { CategorySummary, CategoryType } from './schemas'

/** The latest month against the one before, the way he'd say it: spending up is more spent, income up is more earned. */
export function describeChange(change: CategorySummary['change'], type: CategoryType, today: string): string {
  const before = monthTag(change.previous_month, today)
  const sign = type === 'expense' ? -1 : 1
  const cents = (amount: string) => sign * Math.round(Number(amount) * 100)
  if (cents(change.previous_amount) === 0) return `Nothing in ${before}`
  const moved = cents(change.amount) - cents(change.previous_amount)
  if (moved === 0) return `Same as ${before}`
  return `${moved > 0 ? 'Up' : 'Down'} ${formatBalance((Math.abs(moved) / 100).toFixed(2), 'USD')} on ${before}`
}
