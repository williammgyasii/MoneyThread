import type { ReactNode } from 'react'
import type { BudgetLine, Unbudgeted } from './schemas'
import { CategoryBadge } from '@/components/CategoryBadge'
import { formatBalance } from '@/lib/money'
import { money, muted } from '@/lib/ui'

const usd = (amount: string) => formatBalance(amount, 'USD')
const size = (amount: string) => usd(String(Math.abs(Number(amount))))

// Category, budget, spent, left, progress; the same columns on the header and every row.
export const COLUMNS = 'grid grid-cols-[minmax(0,1.4fr)_6.5rem_6.5rem_8rem_minmax(0,1fr)] items-center gap-3'

const BAR: Record<BudgetLine['standing'], string> = {
  on_track: 'bg-gain',
  reached: 'bg-gain',
  ahead: 'bg-warn',
  over: 'bg-loss',
  short: 'bg-ink/25',
}

// Income still to come is good news, spending left is room; past the line, income beat the plan and spending ran over.
function leftWords({ category, left, standing }: BudgetLine): string {
  const over = Number(left) < 0
  if (category.type === 'income') return over ? `${size(left)} more than expected` : Number(left) === 0 ? 'All in' : `${usd(left)} to come`
  if (over) return `${size(left)} over`
  return standing === 'ahead' ? `${usd(left)} left · on pace to go over` : `${usd(left)} left`
}

const LEFT_TONE: Record<BudgetLine['standing'], string> = { over: 'text-loss', ahead: 'text-warn', on_track: '', reached: 'text-gain', short: '' }

type Editing = { open: boolean; onOpen: () => void; editor: ReactNode }

/** How far through the amount, and on this month a tick where the month is: past the tick is spending ahead. */
export function Meter({ label, actual, amount, standing, pace }: { label: string; actual: string; amount: string; standing: BudgetLine['standing']; pace: number | null }) {
  const filled = Math.min(Number(actual) / Number(amount), 1)
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={Number(amount)}
      aria-valuenow={Number(actual)}
      data-standing={standing}
      className="relative h-2 overflow-hidden rounded-full bg-raised"
    >
      <div className={`h-full rounded-full transition-[width] duration-300 ${BAR[standing]}`} style={{ width: `${filled * 100}%` }} />
      {pace !== null && <span aria-hidden className="absolute inset-y-0 w-0.5 bg-ink/40" style={{ left: `${pace * 100}%` }} />}
    </div>
  )
}

/** A budgeted category as a table row: its budget (click to change), what's in, what's left, and its bar. */
export function BudgetRow({ line, editing, pace }: { line: BudgetLine; editing: Editing; pace: number | null }) {
  return (
    <li aria-label={line.category.name} className="py-2.5">
      <div className={COLUMNS}>
        <span className="min-w-0">
          <CategoryBadge {...line.category} />
        </span>
        <button
          type="button"
          className={`${money} rounded-md px-1.5 py-0.5 text-right ring-line hover:ring-1`}
          aria-label={`Change budget for ${line.category.name}`}
          onClick={editing.onOpen}
        >
          {usd(line.amount)}
        </button>
        <span className={`${money} text-right`}>{usd(line.actual)}</span>
        <span className={`text-right text-sm tabular-nums ${LEFT_TONE[line.standing]}`}>{leftWords(line)}</span>
        <Meter label={`${line.category.name} so far`} actual={line.actual} amount={line.amount} standing={line.standing} pace={line.category.type === 'expense' ? pace : null} />
      </div>
      <span className="sr-only">
        {usd(line.actual)} of {usd(line.amount)}
      </span>
      {editing.open && <div className="mt-2">{editing.editor}</div>}
    </li>
  )
}

/** A category with no budget: what's in this month, and a way to set one, starting from the suggestion. */
export function UnbudgetedRow({ row: unbudgeted, editing }: { row: Unbudgeted; editing: Editing }) {
  return (
    <li aria-label={unbudgeted.category.name} className="py-2">
      <div className="flex items-center gap-3">
        <span className="min-w-0 flex-1">
          <CategoryBadge {...unbudgeted.category} />
        </span>
        <span className={money}>{usd(unbudgeted.actual)}</span>
        {!editing.open && (
          <button
            type="button"
            className="rounded-full px-2.5 py-0.5 text-xs text-ink-muted ring-1 ring-line hover:text-ink"
            aria-label={`Set budget for ${unbudgeted.category.name}`}
            onClick={editing.onOpen}
          >
            {unbudgeted.suggested ? `Budget ${usd(unbudgeted.suggested).replace('.00', '')}?` : 'Set budget'}
          </button>
        )}
      </div>
      {editing.open && <div className="mt-2">{editing.editor}</div>}
      {editing.open && unbudgeted.suggested && <p className={`${muted} mt-1 text-xs`}>Suggested from last month and this month so far.</p>}
    </li>
  )
}
