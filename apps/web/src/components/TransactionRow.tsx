import type { Transaction } from '../api/schemas'
import { formatDay } from '../dates'
import { formatAmount, formatCategory } from '../money'
import { money, moneyIn, row, rowMain, rowSub, rowTitle } from '../ui'

export function TransactionRow({ transaction }: { transaction: Transaction }) {
  const details = [formatCategory(transaction.category), transaction.account_name, transaction.pending ? 'Pending' : null]
  return (
    <li className={row}>
      <span className="w-12 shrink-0 text-xs text-ink-muted">{formatDay(transaction.date)}</span>
      <span className={rowMain}>
        <span className={rowTitle}>{transaction.merchant_name ?? transaction.name}</span>
        <span className={rowSub}>{details.filter(Boolean).join(' · ')}</span>
      </span>
      <span className={Number(transaction.amount) < 0 ? money : moneyIn}>
        {formatAmount(transaction.amount, transaction.iso_currency_code)}
      </span>
    </li>
  )
}
