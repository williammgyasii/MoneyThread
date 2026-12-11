import { formatClock, formatMoment, localDay } from '@/lib/dates'
import type { Transaction } from './schemas'

/** The bank's time under the row's date: 9:12 AM, or Dec 4, 9:30 PM when it falls on another day than the date. */
export function rowTime({ date, time }: Pick<Transaction, 'date' | 'time'>): string | null {
  if (!time) return null
  return localDay(new Date(time)) === date ? formatClock(time) : formatMoment(time)
}
