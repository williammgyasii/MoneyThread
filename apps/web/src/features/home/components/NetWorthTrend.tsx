import { lazy, Suspense, useState, type ReactNode } from 'react'
import { useGetNetWorthHistoryQuery } from '@/features/home/api'
import { netWorthRanges, type NetWorthRange } from '@/features/home/schemas'
import { formatChange } from '@/lib/money'
import { muted, pill } from '@/lib/ui'

const NetWorthChart = lazy(() => import('./charts').then((charts) => ({ default: charts.NetWorthChart })))

type Props = { today: string; height: number; headline: ReactNode }

/** Net worth across a range you pick, with how much it moved; rebuilt days are drawn dashed and said so. */
export function NetWorthTrend({ today, height, headline }: Props) {
  const [range, setRange] = useState<NetWorthRange>('1M')
  const { data, isError } = useGetNetWorthHistoryQuery({ range, today })
  const shown = data?.range === range ? data : undefined
  const change = shown ? Number(shown.change) : 0

  return (
    <>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        {headline}
        <span className={`text-sm font-medium tabular-nums ${change < 0 ? 'text-loss' : 'text-gain'}`}>
          {shown && formatChange(shown.change, shown.change_percent)}
        </span>
      </div>
      {isError && <p className={`${muted} mt-3`}>Couldn't load how your net worth moved. Press Refresh to try again.</p>}
      <div aria-hidden className="-mx-4 mt-3" style={{ height }}>
        {shown && (
          <Suspense fallback={<div className="size-full animate-pulse bg-raised/60" />}>
            <NetWorthChart points={shown.points} height={height} />
          </Suspense>
        )}
      </div>
      <div role="group" aria-label="Range" className="mt-2 grid grid-cols-5">
        {netWorthRanges.map((name) => (
          <button key={name} type="button" aria-pressed={name === range} className={pill} onClick={() => setRange(name)}>
            {name}
          </button>
        ))}
      </div>
      {shown?.points.some((point) => point.estimated) && (
        <p className="mt-2 text-xs text-ink-muted">Earlier days estimated from transactions</p>
      )}
    </>
  )
}
