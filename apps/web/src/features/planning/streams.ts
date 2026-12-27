import type { FiledCategory } from '@/features/categories/schemas'
import { formatDay } from '@/lib/dates'
import { formatAmount } from '@/lib/money'
import type { Recurring, RecurringStream } from './schemas'

export const FREQUENCY_LABELS: Record<string, string> = {
  WEEKLY: 'Weekly',
  BIWEEKLY: 'Every 2 weeks',
  SEMI_MONTHLY: 'Twice a month',
  MONTHLY: 'Monthly',
  ANNUALLY: 'Yearly',
}

export const frequencyLabel = (frequency: string) => FREQUENCY_LABELS[frequency] ?? 'Irregular'

/** The recurring payment a row belongs to: the same name, going the same way. */
export function streamFor(recurring: Recurring | undefined, row: { shown_name: string; amount: string }): RecurringStream | undefined {
  const direction = Number(row.amount) > 0 ? 'inflow' : 'outflow'
  return recurring?.streams.find((stream) => stream.shown_name === row.shown_name && stream.direction === direction)
}

/** "-$40.00 · Weekly · next Dec 13", leaving out what Plaid can't say. */
export function streamDetails(stream: RecurringStream): string {
  const parts = [
    formatAmount(stream.average_amount, stream.iso_currency_code),
    frequencyLabel(stream.frequency),
    stream.predicted_next_date && `next ${formatDay(stream.predicted_next_date)}`,
  ]
  return parts.filter(Boolean).join(' · ')
}

// Shades for what has no category of its own: money in, a bill, anything else.
export const INCOME_COLOR = '#1f8f63'
export const BILL_COLOR = '#b7791f'
const PLAIN_COLOR = '#71717a'

/** The colour a recurring payment shows in: its category's, else green for money in and grey for the rest. */
export function streamColor(categoryId: string | null, amount: string | null, named: Map<string, FiledCategory>): string {
  const category = categoryId ? named.get(categoryId) : undefined
  if (category) return category.color
  return Number(amount ?? 0) > 0 ? INCOME_COLOR : PLAIN_COLOR
}
