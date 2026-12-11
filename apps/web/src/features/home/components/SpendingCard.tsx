import { lazy, Suspense } from 'react'
import { Link } from 'react-router'
import { useGetCategoriesQuery } from '@/features/categories/api'
import { categoriesById } from '@/features/categories/schemas'
import { useGetSpendingQuery } from '@/features/home/api'
import { formatMonthName } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import { money, muted, panelTitle, figure, quietButton, tile } from '@/lib/ui'

const SpendingDonut = lazy(() => import('./charts').then((charts) => ({ default: charts.SpendingDonut })))

/** Money out reads as spent; a category its refunds outweighed reads below zero. */
function spent(amount: string): string {
  return formatBalance(String(-Number(amount)), 'USD')
}

const REST = { name: 'Everything else', color: '#a8a29e' }

/** This month's expenses as a ring by his category, net of refunds, the total in its middle; the same totals as the
 * Categories page. */
export function SpendingCard({ today, className }: { today: string; className: string }) {
  const { data, isError } = useGetSpendingQuery(today)
  const { data: categories } = useGetCategoriesQuery()
  const named = categoriesById(categories)
  const slices = (data?.categories ?? []).map(({ id, amount }) => {
    const category = id === null ? REST : (named.get(id) ?? { name: 'A category', color: REST.color })
    return { key: id ?? 'rest', name: category.name, value: Math.max(0, -Number(amount)), color: category.color, amount }
  })

  return (
    <section aria-label="Spending" className={`${tile} ${className}`}>
      <div className="flex items-start justify-between">
        <h2 className={panelTitle}>Spending{data && ` in ${formatMonthName(data.month)}`}</h2>
        <Link to="/categories" className={quietButton}>
          By category
        </Link>
      </div>
      {isError && <p className={muted}>Couldn't load your spending. Press Refresh to try again.</p>}
      {data && slices.length === 0 && <p className={muted}>Nothing spent yet this month.</p>}
      {data && slices.length > 0 && (
        <div className="flex items-center gap-4 lg:flex-col lg:items-stretch">
          <div className="relative size-28 shrink-0 lg:mx-auto">
            <div aria-hidden className="size-full">
              <Suspense fallback={<div className="size-full animate-pulse rounded-full bg-raised" />}>
                <SpendingDonut slices={slices} />
              </Suspense>
            </div>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-[10px] text-ink-muted">Spent</span>
              <span className={`${figure} text-sm`}>{spent(data.total)}</span>
            </div>
          </div>
          <ul aria-label="Spending by category" className="grid w-full min-w-0 gap-1.5 text-[13px]">
            {slices.map((slice) => (
              <li key={slice.key} className="flex items-center justify-between gap-3">
                <span className="flex min-w-0 items-center gap-2">
                  <span aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ background: slice.color }} />
                  <span className="truncate">{slice.name}</span>
                </span>
                <span className={money}>{spent(slice.amount)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
