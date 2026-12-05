import { Link } from 'react-router'
import type { Transaction } from '../../api/schemas'
import { muted, panelTitle, quietButton, rows, tile } from '../../ui'
import { TransactionRow } from '../TransactionRow'

const RECENT = 5

/** The newest few transactions; the ledger already comes newest first. */
export function RecentTransactionsCard({ transactions, className }: { transactions: Transaction[]; className: string }) {
  return (
    <section aria-label="Recent transactions" className={`${tile} ${className}`}>
      <div className="flex items-start justify-between">
        <h2 className={panelTitle}>Recent transactions</h2>
        <Link to="/transactions" className={quietButton}>
          See all
        </Link>
      </div>
      {transactions.length === 0 ? (
        <p className={muted}>No transactions yet. Plaid can take a minute after linking; press Refresh.</p>
      ) : (
        <ul className={rows}>
          {transactions.slice(0, RECENT).map((transaction) => (
            <TransactionRow key={transaction.id} transaction={transaction} />
          ))}
        </ul>
      )}
    </section>
  )
}
