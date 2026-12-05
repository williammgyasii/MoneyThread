import { Link } from 'react-router'
import type { Dashboard } from '../../api/schemas'
import { formatMoment } from '../../dates'
import { useCountUp } from '../../hooks/useCountUp'
import { formatBalance } from '../../money'
import { figure, muted, panelTitle, tile } from '../../ui'
import { NetWorthTrend } from './NetWorthTrend'

const BUCKETS: { key: keyof Pick<Dashboard, 'cash' | 'investments' | 'credit_owed' | 'loans_owed'>; label: string }[] = [
  { key: 'cash', label: 'Cash' },
  { key: 'investments', label: 'Investments' },
  { key: 'credit_owed', label: 'Credit cards' },
  { key: 'loans_owed', label: 'Loans' },
]

type Props = {
  dashboard: Dashboard | undefined
  isError: boolean
  today: string
  className?: string
  label?: string
  chartHeight?: number
}

/** The one number that leads the page, how it moved over a range, and the four totals it is made of. */
export function NetWorthCard({ dashboard, isError, today, className = '', label = 'Net worth', chartHeight = 130 }: Props) {
  return (
    <section aria-label={label} className={`${tile} ${className}`}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className={panelTitle}>Net worth</h2>
        {dashboard?.as_of && <span className="text-xs text-ink-muted">as of {formatMoment(dashboard.as_of)}</span>}
      </div>
      {isError && <p className={muted}>Couldn't load your net worth. Press Refresh to try again.</p>}
      {dashboard && (
        <>
          <NetWorthTrend today={today} height={chartHeight} headline={<NetWorthNumber amount={dashboard.net_worth} />} />
          <NetWorthBuckets dashboard={dashboard} />
        </>
      )}
    </section>
  )
}

/** Cash, investments, cards and loans; each opens Accounts. */
function NetWorthBuckets({ dashboard }: { dashboard: Dashboard }) {
  return (
    <div className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-lg bg-line ring-1 ring-line lg:grid-cols-4">
      {BUCKETS.map(({ key, label }) => (
        <Link key={key} to="/accounts" className="bg-surface px-3 py-2.5 transition-colors duration-200 hover:bg-canvas">
          <span className="block font-mono text-[10px] uppercase tracking-[0.14em] text-ink-muted">{label}</span>
          <span className="mt-0.5 block text-sm font-medium tabular-nums tracking-[-0.01em]">{formatBalance(dashboard[key], 'USD')}</span>
        </Link>
      ))}
    </div>
  )
}

/** Counts up to the balance when it first shows or changes; the exact cents are always what it lands on. */
function NetWorthNumber({ amount }: { amount: string }) {
  const shown = useCountUp(Number(amount))
  const landed = shown === Number(amount)
  return (
    <p className={`${figure} whitespace-nowrap text-[1.75rem] leading-tight md:text-3xl`}>
      {formatBalance(landed ? amount : shown.toFixed(2), 'USD')}
    </p>
  )
}
