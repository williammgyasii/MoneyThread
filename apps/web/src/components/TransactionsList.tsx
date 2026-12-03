import type { Transaction } from '../api/schemas'
import { formatAmount, formatCategory } from '../money'

const dayFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })

export function TransactionsList({ transactions }: { transactions: Transaction[] }) {
  return (
    <section aria-label="Transactions" className="panel">
      <h2>Transactions</h2>
      {transactions.length === 0 ? (
        <p className="muted">No transactions yet. Plaid can take a minute after linking; press Refresh.</p>
      ) : (
        <ul className="rows">
          {transactions.map((transaction) => {
            const amount = Number(transaction.amount)
            const details = [formatCategory(transaction.category), transaction.account_name, transaction.pending ? 'Pending' : null]
            return (
              <li key={transaction.id} className="row">
                <span className="row-date">{dayFormat.format(new Date(`${transaction.date}T00:00:00Z`))}</span>
                <span className="row-main">
                  <span>{transaction.merchant_name ?? transaction.name}</span>
                  <span className="row-sub">{details.filter(Boolean).join(' · ')}</span>
                </span>
                <span className={`money ${amount < 0 ? 'out' : 'in'}`}>
                  {formatAmount(transaction.amount, transaction.iso_currency_code)}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
