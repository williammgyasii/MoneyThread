import { accountLabel } from '@/lib/accounts'
import type { Transaction } from './schemas'

/** Where a move between your own accounts went or came from: To SoFi Savings ••8238. */
export function transferLabel({ amount, counterpart }: Pick<Transaction, 'amount' | 'counterpart'>): string | null {
  if (!counterpart) return null
  return `${Number(amount) < 0 ? 'To' : 'From'} ${accountLabel(counterpart.account)}`
}
