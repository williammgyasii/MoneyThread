import { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { useGetBudgetQuery } from './api'
import { BudgetMonths } from './BudgetMonths'
import { BudgetRow, COLUMNS, Meter, UnbudgetedRow } from './BudgetRow'
import type { Budget, BudgetLine } from './schemas'
import { SetBudget } from './SetBudget'
import { FIRST_MONTH, formatMonthTitle, localDay } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import { eyebrow, figure, muted, notice, pageTitle, panel, panelTitle, rows } from '@/lib/ui'

const usd = (amount: string) => formatBalance(amount, 'USD')

// `?month=2026-11`; none, a bad one, or one outside his months reads this month.
function readMonth(params: URLSearchParams, thisMonth: string): string {
  const asked = params.get('month')
  return asked !== null && /^\d{4}-(0[1-9]|1[0-2])$/.test(asked) && asked < thisMonth && asked >= FIRST_MONTH ? asked : thisMonth
}

/** How far through the month today is, for the tick on each bar; none for a month already over. */
function monthPace(month: string, today: string): number | null {
  if (today.slice(0, 7) !== month) return null
  const [year, m] = month.split('-').map(Number)
  return Number(today.slice(8)) / new Date(Date.UTC(year, m, 0)).getUTCDate()
}

function Small({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className={eyebrow}>{label}</span>
      <span className={`${figure} text-base`}>{value}</span>
    </div>
  )
}

/** The month at a glance: one number, what's left to spend, with a bar; then what was planned and what came in. */
function Summary({ budget, label, pace }: { budget: Budget; label: string; pace: number | null }) {
  const { expense, income } = budget.totals
  const over = Number(expense.left) < 0
  const standing = over ? 'over' : pace !== null && Number(expense.actual) / Number(expense.budgeted) > pace ? 'ahead' : 'on_track'
  return (
    <section aria-label={label} className={`${panel} mb-4 grid gap-4 sm:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]`}>
      {Number(expense.budgeted) > 0 && (
        <div className="flex min-w-0 flex-col gap-2">
          <span className={eyebrow}>{over ? 'Over budget' : 'Left to spend'}</span>
          <span className={`${figure} text-3xl ${over ? 'text-loss' : ''}`}>{usd(String(Math.abs(Number(expense.left))))}</span>
          <Meter label="Spent of budget" actual={expense.actual} amount={expense.budgeted} standing={standing} pace={pace} />
          <span className={`${muted} text-xs`}>
            Spent {usd(expense.actual)} of {usd(expense.budgeted)}
            {pace !== null && ` · ${Math.round(pace * 100)}% of the month gone`}
          </span>
        </div>
      )}
      <div className="flex flex-wrap content-start gap-x-6 gap-y-3">
        <Small label="Budgeted" value={usd(expense.budgeted)} />
        <Small label="Spent" value={usd(expense.actual)} />
        {Number(income.budgeted) > 0 && <Small label="Received" value={`${usd(income.actual)} of ${usd(income.budgeted)}`} />}
      </div>
    </section>
  )
}

const HEADINGS: Record<BudgetLine['category']['type'], [string, string, string]> = {
  expense: ['Budget', 'Spent', 'Left'],
  income: ['Expected', 'Received', 'To come'],
  transfer: ['Budget', 'Moved', 'Left'],
}

/** His budgets for one month as a table, with the categories still without one folded away below. */
export function BudgetPage() {
  const today = localDay()
  const thisMonth = today.slice(0, 7)
  const [params, setParams] = useSearchParams()
  const month = readMonth(params, thisMonth)
  const pace = monthPace(month, today)
  const { data, isError } = useGetBudgetQuery({ month, today })
  const [editing, setEditing] = useState<string | null>(null)
  const [showUnbudgeted, setShowUnbudgeted] = useState(false)
  const move = (next: string) => {
    setEditing(null)
    setParams(next === thisMonth ? {} : { month: next })
  }

  const editingOf = (categoryId: string, name: string, amount: string | null, start: string | null = null) => ({
    open: editing === categoryId,
    onOpen: () => setEditing(categoryId),
    editor: <SetBudget categoryId={categoryId} name={name} amount={amount} start={start} onDone={() => setEditing(null)} />,
  })
  const lines = (type: BudgetLine['category']['type']) => data?.budgeted.filter((line) => line.category.type === type) ?? []
  // With nothing budgeted yet, the list to pick from is the page; once there are budgets it folds away.
  const unbudgetedOpen = showUnbudgeted || data?.budgeted.length === 0
  const unbudgetedSpent = data?.not_budgeted.filter((r) => r.category.type === 'expense').reduce((sum, r) => sum + Number(r.actual), 0) ?? 0

  return (
    <>
      <h1 className={pageTitle}>Budget</h1>
      <BudgetMonths month={month} thisMonth={thisMonth} today={today} onPick={move} />
      {isError && <p className={notice}>The budget didn’t load. Try again in a moment.</p>}
      {data?.month === month && (
        <>
          {data.budgeted.length === 0 ? (
            <p className={`${muted} mb-4`}>No budgets yet. Set one on a category below.</p>
          ) : (
            <Summary budget={data} label={month === thisMonth ? 'This month' : formatMonthTitle(month)} pace={pace} />
          )}
          {(['expense', 'income'] as const).map((type) => {
            const shown = lines(type)
            const title = type === 'income' ? 'Income' : 'Expenses'
            const [amount, actual, left] = HEADINGS[type]
            return (
              shown.length > 0 && (
                <section key={type} aria-label={title} className={`${panel} mb-4`}>
                  <div className={`${COLUMNS} border-b border-line pb-2 text-xs text-ink-muted`}>
                    <h2 className={panelTitle}>{title}</h2>
                    <span className="text-right">{amount}</span>
                    <span className="text-right">{actual}</span>
                    <span className="text-right">{left}</span>
                    <span>Progress</span>
                  </div>
                  <ul className={rows}>
                    {shown.map((line) => (
                      <BudgetRow key={line.category.id} line={line} pace={pace} editing={editingOf(line.category.id, line.category.name, line.amount)} />
                    ))}
                  </ul>
                </section>
              )
            )
          })}
          {data.not_budgeted.length > 0 && (
            <section aria-label="Not budgeted" className={panel}>
              <button
                type="button"
                aria-expanded={unbudgetedOpen}
                className="flex w-full items-center gap-2 text-left"
                onClick={() => setShowUnbudgeted(!unbudgetedOpen)}
              >
                <h2 className={`${panelTitle} flex-1`}>
                  {data.not_budgeted.length} {data.not_budgeted.length === 1 ? 'category' : 'categories'} without a budget
                </h2>
                <span className={`${muted} text-xs`}>{usd(unbudgetedSpent.toFixed(2))} spent</span>
                <ChevronDown aria-hidden className={`size-4 text-ink-muted transition-transform ${unbudgetedOpen ? 'rotate-180' : ''}`} />
              </button>
              {unbudgetedOpen && (
                <ul className={`${rows} mt-2`}>
                  {data.not_budgeted.map((row) => (
                    <UnbudgetedRow key={row.category.id} row={row} editing={editingOf(row.category.id, row.category.name, null, row.suggested)} />
                  ))}
                </ul>
              )}
            </section>
          )}
        </>
      )}
    </>
  )
}
