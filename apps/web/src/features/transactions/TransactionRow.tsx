import { categoryColor, categoryName } from './category'
import type { Transaction } from './schemas'
import { Logo } from '@/components/Logo'
import { formatDay } from '@/lib/dates'
import { formatAmount } from '@/lib/money'
import { money, moneyIn, row, rowMain, rowSub, rowTitle } from '@/lib/ui'

export function TransactionRow({ transaction }: { transaction: Transaction }) {
  const shown = transaction.merchant_name ?? transaction.name
  const details = [categoryName(transaction), transaction.account.name, transaction.pending ? 'Pending' : null]
  return (
    <li className={row}>
      <span className="w-12 shrink-0 text-xs text-ink-muted">{formatDay(transaction.date)}</span>
      <Logo src={transaction.logo_url} name={shown} color={categoryColor(transaction)} tone="soft" />
      <span className={rowMain}>
        <span className={rowTitle}>{shown}</span>
        <span className={rowSub}>{details.filter(Boolean).join(' · ')}</span>
      </span>
      <span className={Number(transaction.amount) < 0 ? money : moneyIn}>
        {formatAmount(transaction.amount, transaction.iso_currency_code)}
      </span>
    </li>
  )
}
