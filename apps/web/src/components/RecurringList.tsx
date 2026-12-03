import { useGetRecurringQuery } from '../api/moneyDetailsApi'
import { formatDay } from '../dates'
import { formatAmount } from '../money'

const FREQUENCY_LABELS: Record<string, string> = {
  WEEKLY: 'Weekly',
  BIWEEKLY: 'Every 2 weeks',
  SEMI_MONTHLY: 'Twice a month',
  MONTHLY: 'Monthly',
  ANNUALLY: 'Yearly',
}

/** Money that comes in and goes out on a schedule, and what it comes to per month. */
export function RecurringList() {
  const { data, isError } = useGetRecurringQuery()

  return (
    <section aria-label="Recurring" className="panel">
      <h2>Recurring</h2>
      {isError && <p className="muted">Couldn't load your recurring money. Press Refresh to try again.</p>}
      {data && data.streams.length === 0 && (
        <p className="muted">Plaid needs a few months of transactions to spot money that comes and goes on a schedule.</p>
      )}
      {data && data.streams.length > 0 && (
        <>
          <p className="totals">
            <span>
              In <span className="money in">{formatAmount(data.monthly_in, 'USD')}</span> a month
            </span>
            <span>
              Out <span className="money">{formatAmount(data.monthly_out, 'USD')}</span> a month
            </span>
            {data.streams.some((stream) => stream.is_transfer) && (
              <span>Transfers between your accounts are not counted.</span>
            )}
          </p>
          <ul className="rows">
            {data.streams.map((stream) => {
              const details = [
                FREQUENCY_LABELS[stream.frequency] ?? 'Irregular',
                stream.predicted_next_date && `next ${formatDay(stream.predicted_next_date)}`,
                stream.account_name,
              ]
              return (
                <li key={stream.id} className="row">
                  <span className="row-main">
                    <span>
                      {stream.merchant_name ?? stream.description}
                      {stream.is_transfer && <span className="badge transfer">Transfer</span>}
                    </span>
                    <span className="row-sub">{details.filter(Boolean).join(' · ')}</span>
                  </span>
                  <span className={`money ${stream.direction === 'inflow' ? 'in' : 'out'}`}>
                    {formatAmount(stream.average_amount, stream.iso_currency_code)}
                  </span>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </section>
  )
}
