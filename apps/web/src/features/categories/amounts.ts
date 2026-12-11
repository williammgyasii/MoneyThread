import { formatBalance } from '@/lib/money'
import type { CategoryType } from './schemas'

/** What a page shows: money out counts as spent, money in as earned; a transfer keeps its sign. */
export function shown(type: CategoryType, total: string): string {
  return formatBalance(type === 'expense' ? String(-Number(total)) : total, 'USD')
}

/** Transactions on the rows an amount adds up: settled only, as the totals are. */
export function rowsOf(categoryId: string, months: string[]): string {
  const params = new URLSearchParams([
    ['category', categoryId],
    ['pending', 'false'],
    ...months.map((month): [string, string] => ['month', month]),
  ])
  return `/transactions?${params}`
}
