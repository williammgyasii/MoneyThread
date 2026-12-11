import { lazy, Suspense } from 'react'
import { Link } from 'react-router'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { localDay, monthTag } from '@/lib/dates'
import { figure, money, muted, notice, panelTitle, quietButton, rows } from '@/lib/ui'
import { rowsOf, shown } from './amounts'
import { useGetCategorySummaryQuery } from './api'
import { describeChange } from './change'
import { FilteredRows } from '@/features/transactions/FilteredRows'
import type { CategorySummary, CategoryType, FiledCategory } from './schemas'

const CategoryMonthsChart = lazy(() => import('./charts').then((charts) => ({ default: charts.CategoryMonthsChart })))

const TOTAL_WORD: Record<CategoryType, string> = { expense: 'Spent', income: 'Earned', transfer: 'Moved' }

type Props = { openId: string | null; category: FiledCategory | undefined; months: string[]; onClose: () => void }

/** One category in the tagged months: its figures, a bar per month, its biggest merchants, and its rows. */
export function CategorySheet({ openId, category, months, onClose }: Props) {
  return (
    <Sheet open={openId !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="gap-0 overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-lg">
        {openId && <SheetBody id={openId} category={category} months={months} />}
      </SheetContent>
    </Sheet>
  )
}

function SheetBody({ id, category, months }: { id: string; category: FiledCategory | undefined; months: string[] }) {
  const today = localDay()
  const { data: summary, isError } = useGetCategorySummaryQuery({ id, months, today })
  const name = category?.name ?? 'A category'
  const type = category?.type ?? 'expense'

  return (
    <>
      <SheetHeader className="gap-1 border-b border-line p-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <span aria-hidden className="size-3 shrink-0 rounded-full" style={{ backgroundColor: category?.color }} />
          <SheetTitle className="truncate text-lg font-semibold">{name}</SheetTitle>
        </div>
        <SheetDescription>{months.length > 0 ? months.map((month) => monthTag(month, today)).join(', ') : 'Every month'}</SheetDescription>
      </SheetHeader>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 p-6">
        {isError && <p className={notice}>The figures didn’t load. Try again in a moment.</p>}
        {summary && <Dashboard summary={summary} type={type} color={category?.color ?? '#a8a29e'} months={months} today={today} />}
        <section aria-labelledby="category-rows">
          <div className="mb-1 flex items-center justify-between gap-3">
            <h3 id="category-rows" className={panelTitle}>
              Transactions
            </h3>
            <Link to={rowsOf(id, months)} className={quietButton}>
              See all in Transactions
            </Link>
          </div>
          <FilteredRows label={`Transactions in ${name}`} filters={{ categories: [id], months }} empty="No settled rows in these months." />
        </section>
      </div>
    </>
  )
}

type DashboardProps = { summary: CategorySummary; type: CategoryType; color: string; months: string[]; today: string }

function Dashboard({ summary, type, color, months, today }: DashboardProps) {
  const bars = summary.months.map((bar) => ({
    label: monthTag(bar.month, today),
    amount: Math.max(0, type === 'expense' ? -Number(bar.total) : Math.abs(Number(bar.total))),
    tagged: months.length === 0 || months.includes(bar.month),
  }))
  return (
    <>
      <ul aria-label="Figures" className="grid grid-cols-2 gap-3">
        <Figure label={TOTAL_WORD[type]} value={shown(type, summary.total)} />
        <Figure label="Rows" value={String(summary.count)} />
        <Figure label="Average" value={shown(type, summary.average)} />
        <Figure label={`vs ${monthTag(summary.change.previous_month, today)}`} value={describeChange(summary.change, type, today)} />
      </ul>
      <figure aria-label="By month">
        <Suspense fallback={<div className="h-[140px]" />}>
          <CategoryMonthsChart bars={bars} color={color} />
        </Suspense>
      </figure>
      <section aria-labelledby="category-merchants">
        <h3 id="category-merchants" className={panelTitle}>
          Top merchants
        </h3>
        {summary.merchants.length === 0 ? (
          <p className={muted}>No merchants in these months.</p>
        ) : (
          <ul aria-label="Top merchants" className={rows}>
            {summary.merchants.map((merchant) => (
              <li key={merchant.name} className="flex items-center gap-3 py-2 text-sm">
                <span className="min-w-0 flex-1 truncate" title={merchant.name}>{merchant.name}</span>
                <span className="text-xs tabular-nums text-ink-muted">{merchant.count}</span>
                <span className={`${money} w-24 text-right`}>{shown(type, merchant.total)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <li className="min-w-0 rounded-lg bg-raised p-3" title={value}>
      <span className="block text-xs text-ink-muted">{label}</span>
      <span className={`${figure} block truncate text-base`}>{value}</span>
    </li>
  )
}
