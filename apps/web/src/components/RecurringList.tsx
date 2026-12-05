import { useGetRecurringQuery } from '../api/moneyDetailsApi'
import { formatDay } from '../dates'
import { formatAmount } from '../money'
import { money, moneyIn, muted, panel, row, rowMain, rows, rowSub, rowTitle, rowTitleWithTag, transferBadge } from '../ui'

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
    <section aria-label="Recurring" className={panel}>
      {isError && <p className={muted}>Couldn't load your recurring money. Press Refresh to try again.</p>}
      {data && data.streams.length === 0 && (
        <p className={muted}>Plaid needs a few months of transactions to spot money that comes and goes on a schedule.</p>
      )}
      {data && data.streams.length > 0 && (
        <>
          <p className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-muted">
            <span>
              In <span className={moneyIn}>{formatAmount(data.monthly_in, 'USD')}</span> a month
            </span>
            <span>
              Out <span className={`${money} text-ink`}>{formatAmount(data.monthly_out, 'USD')}</span> a month
            </span>
            {data.streams.some((stream) => stream.is_transfer) && (
              <span>Transfers between your accounts are not counted.</span>
            )}
          </p>
          <ul className={rows}>
            {data.streams.map((stream) => {
              const details = [
                FREQUENCY_LABELS[stream.frequency] ?? 'Irregular',
                stream.predicted_next_date && `next ${formatDay(stream.predicted_next_date)}`,
                stream.account_name,
              ]
              return (
                <li key={stream.id} className={row}>
                  <span className={rowMain}>
                    <span className={rowTitleWithTag}>
                      <span className={rowTitle}>{stream.merchant_name ?? stream.description}</span>
                      {stream.is_transfer && <span className={transferBadge}>Transfer</span>}
                    </span>
                    <span className={rowSub}>{details.filter(Boolean).join(' · ')}</span>
                  </span>
                  <span className={stream.direction === 'inflow' ? moneyIn : money}>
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
