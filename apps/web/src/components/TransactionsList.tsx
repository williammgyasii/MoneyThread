import type { Transaction } from '../api/schemas'
import { muted, panel, rows } from '../ui'
import { TransactionRow } from './TransactionRow'

export function TransactionsList({ transactions }: { transactions: Transaction[] }) {
  return (
    <section aria-label="Transactions" className={panel}>
      {transactions.length === 0 ? (
        <p className={muted}>No transactions yet. Plaid can take a minute after linking; press Refresh.</p>
      ) : (
        <ul className={rows}>
          {transactions.map((transaction) => (
            <TransactionRow key={transaction.id} transaction={transaction} />
          ))}
        </ul>
      )}
    </section>
  )
}
