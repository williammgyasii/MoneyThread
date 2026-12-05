import { Link } from 'react-router'
import { useGetRecentTransactionsQuery } from '@/features/transactions/api'
import { TransactionRow } from '@/features/transactions/TransactionRow'
import { muted, panelTitle, quietButton, rows, tile } from '@/lib/ui'

/** The newest few transactions, asked of the server on their own. */
export function RecentTransactionsCard({ className }: { className: string }) {
  const { data, isError } = useGetRecentTransactionsQuery()

  return (
    <section aria-label="Recent transactions" className={`${tile} ${className}`}>
      <div className="flex items-start justify-between">
        <h2 className={panelTitle}>Recent transactions</h2>
        <Link to="/transactions" className={quietButton}>
          See all
        </Link>
      </div>
      {isError && <p className={muted}>Couldn't load your transactions. Press Refresh to try again.</p>}
      {data?.transactions.length === 0 && (
        <p className={muted}>No transactions yet. Plaid can take a minute after linking; press Refresh.</p>
      )}
      {data && data.transactions.length > 0 && (
        <ul className={rows}>
          {data.transactions.map((transaction) => (
            <TransactionRow key={transaction.id} transaction={transaction} />
          ))}
        </ul>
      )}
    </section>
  )
}
