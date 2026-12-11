import { useState } from 'react'
import { ChevronRight } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { MonthTags } from '@/components/MonthTags'
import { localDay } from '@/lib/dates'
import { figure, money, muted, notice, pageTitle, panel, plainButton } from '@/lib/ui'
import { shown } from './amounts'
import { useGetCategoriesQuery, useGetCategoryTotalsQuery } from './api'
import { CategoriesPanel } from './CategoriesPanel'
import { CategorySheet } from './CategorySheet'
import { categoriesById, TYPE_LABELS, withEmptyCategories, type CategoryTotals, type CategoryType, type FiledCategory } from './schemas'

// In the address, All is written out so that no months can mean "this month", where the page opens.
const ALL = 'all'
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/
const SHOWN: CategoryType[] = ['expense', 'income', 'transfer']

function readMonths(params: URLSearchParams, today: string): string[] {
  const named = params.getAll('month')
  if (named.includes(ALL)) return []
  const months = named.filter((month) => MONTH.test(month))
  return months.length > 0 ? months : [today.slice(0, 7)]
}

type TypeTotals = CategoryTotals['types'][number]

type TableProps = { totals: TypeTotals; named: Map<string, FiledCategory>; onOpen: (categoryId: string) => void }

function TypeTable({ totals, named, onOpen }: TableProps) {
  const label = TYPE_LABELS[totals.type]
  const headingId = `totals-${totals.type}`
  const transfer = totals.type === 'transfer'
  return (
    <section aria-labelledby={headingId} className={`${panel} ${transfer ? 'opacity-75' : ''}`}>
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h2 id={headingId} className="text-sm font-semibold">
          {label}
        </h2>
        {transfer ? <span className={muted}>Not counted as spending or income</span> : <span className={figure}>{shown(totals.type, totals.total)}</span>}
      </div>
      <ul className="divide-y divide-line">
        {totals.categories.map(({ id, total, count }) => {
          const category = named.get(id)
          return (
            <li key={id}>
              <button
                type="button"
                onClick={() => onOpen(id)}
                className="flex w-full items-center gap-2.5 rounded-md px-1 py-2 text-left text-sm transition-colors hover:bg-raised"
              >
                <span aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ backgroundColor: category?.color }} />
                <span data-cell className="min-w-0 flex-1 truncate">
                  {category?.name ?? 'A category'}
                </span>
                <span data-cell className="w-12 text-right text-xs tabular-nums text-ink-muted">
                  {count}
                </span>
                <span data-cell className={`${money} w-28 text-right`}>
                  {shown(totals.type, total)}
                </span>
                <ChevronRight aria-hidden className="size-4 shrink-0 text-ink-muted" />
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** His spending by category in the months he tags; a category opens its own sheet. */
export function CategoriesPage() {
  const [params, setParams] = useSearchParams()
  const [editing, setEditing] = useState(false)
  const months = readMonths(params, localDay())
  const { data: totals, isError } = useGetCategoryTotalsQuery(months)
  const { data: categories } = useGetCategoriesQuery()
  const named = categoriesById(categories)
  const listed = totals ? withEmptyCategories(totals, categories) : []
  const filed = SHOWN.flatMap((type) => listed.filter((t) => t.type === type && t.categories.length > 0))

  const openId = params.get('open')
  const shownWith = (change: (next: URLSearchParams) => void) =>
    setParams((current) => {
      const next = new URLSearchParams(current)
      change(next)
      return next
    })

  const tag = (picked: string[]) =>
    setParams(picked.length > 0 ? picked.map((month): [string, string] => ['month', month]) : [['month', ALL]])

  return (
    <>
      <div className="flex items-start justify-between gap-3">
        <h1 className={pageTitle}>Categories</h1>
        <button type="button" className={plainButton} onClick={() => setEditing(true)}>
          Edit categories
        </button>
      </div>
      <div className="mb-4">
        <MonthTags selected={months} onChange={tag} />
      </div>
      {isError && <p className={notice}>The totals didn’t load. Try again in a moment.</p>}
      {totals && totals.types.every((t) => t.categories.length === 0) && <p className={muted}>Nothing filed in these months.</p>}
      <div className="grid gap-4">
        {filed.map((typeTotals) => (
          <TypeTable key={typeTotals.type} totals={typeTotals} named={named} onOpen={(id) => shownWith((next) => next.set('open', id))} />
        ))}
      </div>
      <CategorySheet
        openId={openId}
        category={openId ? named.get(openId) : undefined}
        months={months}
        onClose={() => shownWith((next) => next.delete('open'))}
      />
      <CategoriesPanel open={editing} onOpenChange={setEditing} />
    </>
  )
}
