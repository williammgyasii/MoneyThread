import { lazy, Suspense } from 'react'
import { useGetCashFlowQuery } from '../../api/insightsApi'
import { formatMonth, formatMonthShort } from '../../dates'
import { formatAmount } from '../../money'
import { muted, panelTitle, tile } from '../../ui'

const CashFlowChart = lazy(() => import('./charts').then((charts) => ({ default: charts.CashFlowChart })))

const chartSpace = 'h-[150px]'

/** Six months of money in against money out, as bars; the numbers are also listed for screen readers. */
export function CashFlowCard({ today, className }: { today: string; className: string }) {
  const { data, isError } = useGetCashFlowQuery(today)

  return (
    <section aria-label="Cash flow" className={`${tile} ${className}`}>
      <div className="flex items-center justify-between">
        <h2 className={panelTitle}>Cash flow</h2>
        <div aria-hidden className="mb-3 flex gap-4 text-xs text-ink-muted">
          <span className="flex items-center gap-1.5">
            <span className="size-2 rounded-full bg-money-in" />
            In
          </span>
          <span className="flex items-center gap-1.5">
            <span className="size-2 rounded-full bg-money-out" />
            Out
          </span>
        </div>
      </div>
      {isError && <p className={muted}>Couldn't load your cash flow. Press Refresh to try again.</p>}
      {data && (
        <>
          <div aria-hidden className={chartSpace}>
            <Suspense fallback={<div className={`${chartSpace} animate-pulse rounded-xl bg-raised`} />}>
              <CashFlowChart
                months={data.months.map((m) => ({
                  label: formatMonthShort(m.month),
                  moneyIn: Number(m.money_in),
                  moneyOut: Math.abs(Number(m.money_out)),
                }))}
              />
            </Suspense>
          </div>
          <ul aria-label="Money in and out by month" className="sr-only">
            {data.months.map((m) => (
              <li key={m.month}>
                {formatMonth(m.month)}: in {formatAmount(m.money_in, 'USD')}, out {formatAmount(m.money_out, 'USD')}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
