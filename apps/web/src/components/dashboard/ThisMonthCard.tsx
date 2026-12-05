import { Link } from 'react-router'
import { useGetRecurringQuery } from '../../api/moneyDetailsApi'
import { formatAmount } from '../../money'
import { moneyIn, muted, panelTitle, quietButton, tile } from '../../ui'

/** Money in and out on a schedule, per month, transfers left out; the numbers come from the Recurring page. */
export function ThisMonthCard({ className }: { className: string }) {
  const { data, isError } = useGetRecurringQuery()

  return (
    <section aria-label="This month" className={`${tile} ${className}`}>
      <div className="flex items-start justify-between">
        <h2 className={panelTitle}>This month</h2>
        <Link to="/recurring" className={quietButton}>
          See recurring
        </Link>
      </div>
      {isError && <p className={muted}>Couldn't load your recurring money. Press Refresh to try again.</p>}
      {data && (
        <dl className="grid grid-cols-2 gap-3">
          <div>
            <dt className="text-xs text-ink-muted">In</dt>
            <dd className={`${moneyIn} text-lg font-semibold`}>{formatAmount(data.monthly_in, 'USD')}</dd>
          </div>
          <div>
            <dt className="text-xs text-ink-muted">Out</dt>
            <dd className="whitespace-nowrap text-lg font-semibold tabular-nums text-money-out">{formatAmount(data.monthly_out, 'USD')}</dd>
          </div>
        </dl>
      )}
    </section>
  )
}
