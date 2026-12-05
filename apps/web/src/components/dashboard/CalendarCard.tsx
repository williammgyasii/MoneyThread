import { useState } from 'react'
import { useGetCalendarQuery } from '../../api/insightsApi'
import type { CalendarItem } from '../../api/schemas'
import { addMonths, formatDay, formatMonthName, formatMonthTitle } from '../../dates'
import { formatAmount, formatBalance, formatCompact } from '../../money'
import {
  billBadge,
  eyebrow,
  money,
  moneyIn,
  muted,
  quietButton,
  row,
  rowMain,
  rows,
  rowTitle,
  rowTitleWithTag,
  figure,
  tile,
  transferBadge,
} from '../../ui'

const WEEKDAYS = ['S', 'M', 'T', 'W', 'T', 'F', 'S']

function daysIn(month: string): string[] {
  const [year, monthNumber] = month.split('-').map(Number)
  const count = new Date(Date.UTC(year, monthNumber, 0)).getUTCDate()
  return Array.from({ length: count }, (_, i) => `${month}-${String(i + 1).padStart(2, '0')}`)
}

function blanksBefore(month: string): number {
  return new Date(`${month}-01T00:00:00Z`).getUTCDay()
}

function blanksAfter(month: string): number {
  return (7 - ((blanksBefore(month) + daysIn(month).length) % 7)) % 7
}

function dotColor(item: CalendarItem): string {
  if (item.kind === 'bill') return 'bg-warn'
  return Number(item.amount) > 0 ? 'bg-money-in' : 'bg-money-out'
}

// Four solid shades of the accent, darker for the days nearer the month's biggest. Solid, not see-through:
// the grid's hairlines are the gaps between cells, and a see-through cell would show the line colour.
const SHADES = ['bg-[#eef2fe]', 'bg-[#dde6fd]', 'bg-[#c3d2fb]', 'bg-[#a3baf8]']

function shade(spent: number, most: number): string {
  return SHADES[Math.max(0, Math.ceil((spent / most) * SHADES.length) - 1)]
}

const size = (amount: string) => formatBalance(amount.replace(/^-/, ''), 'USD')

type Props = { today: string; className: string }

/** A month of spending and what is due: each day shows what went out, tap one to see it; the arrows move a month. */
export function CalendarCard({ today, className }: Props) {
  const [month, setMonth] = useState(today.slice(0, 7))
  const [picked, setPicked] = useState<string | null>(today)
  const { data, isError } = useGetCalendarQuery({ month, today })
  const days = new Map((data?.month === month ? data.days : []).map((day) => [day.date, day]))
  const spentDays = [...days.values()].flatMap((day) => (day.spent ? [Math.abs(Number(day.spent))] : []))
  const most = Math.max(0, ...spentDays)
  const monthSpent = spentDays.reduce((sum, amount) => sum + amount, 0).toFixed(2)
  const pickedDay = picked ? days.get(picked) : undefined
  const pickedItems = pickedDay?.items ?? []
  const monthName = formatMonthName(month)

  function moveBy(count: number) {
    const next = addMonths(month, count)
    setMonth(next)
    setPicked(next === today.slice(0, 7) ? today : null)
  }

  return (
    <section aria-label="Calendar" className={`${tile} ${className}`}>
      <div className="mb-3 flex items-center justify-between">
        <h2 className={eyebrow}>{formatMonthTitle(month)}</h2>
        <div className="flex gap-1">
          <button type="button" aria-label="Previous month" className={quietButton} onClick={() => moveBy(-1)}>
            ‹
          </button>
          <button type="button" aria-label="Next month" className={quietButton} onClick={() => moveBy(1)}>
            ›
          </button>
        </div>
      </div>
      {data?.month === month && (
        <p className="mb-3">
          <span className="block text-xs text-ink-muted">Spent in {monthName}</span>
          <span className={`${figure} text-xl`}>{formatBalance(monthSpent, 'USD')}</span>
        </p>
      )}
      {isError && <p className={muted}>Couldn't load your calendar. Press Refresh to try again.</p>}
      <div aria-hidden className="grid grid-cols-7 pb-1 font-mono text-[10px] text-ink-muted">
        {WEEKDAYS.map((weekday, i) => (
          <span key={i} className="px-1.5">
            {weekday}
          </span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg bg-line ring-1 ring-line">
        {Array.from({ length: blanksBefore(month) }, (_, i) => (
          <span key={`blank-${i}`} className="bg-canvas" />
        ))}
        {daysIn(month).map((date) => {
          const { spent = null, items = [] } = days.get(date) ?? {}
          const day = Number(date.slice(8))
          const isPicked = date === picked
          const label = [`${day} ${monthName}`, spent && `spent ${size(spent)}`, items.length && `${items.length} due`]
          return (
            <button
              key={date}
              type="button"
              aria-label={label.filter(Boolean).join(', ')}
              aria-pressed={isPicked}
              onClick={() => setPicked(date)}
              className={`relative flex h-10 min-w-0 flex-col items-start justify-between p-1 text-left text-[10px] tabular-nums transition-colors duration-200 ${
                spent ? `${shade(Math.abs(Number(spent)), most)} text-ink` : 'bg-surface text-ink-muted hover:bg-canvas hover:text-ink'
              } ${isPicked ? 'z-10 ring-2 ring-inset ring-ink' : ''} ${date === today ? 'font-semibold text-ink' : ''}`}
            >
              {day}
              {spent && <span className="font-medium">{formatCompact(spent)}</span>}
              <span className="absolute right-1.5 top-1.5 flex gap-0.5">
                {items.slice(0, 3).map((item, i) => (
                  <span key={i} className={`size-1.5 rounded-full ${dotColor(item)}`} />
                ))}
              </span>
            </button>
          )
        })}
        {Array.from({ length: blanksAfter(month) }, (_, i) => (
          <span key={`after-${i}`} className="bg-canvas" />
        ))}
      </div>
      <div className="mt-4 border-t border-line pt-3">
        {!picked && <p className={muted}>Pick a day to see what you spent and what's due.</p>}
        {pickedDay?.spent && <p className="mb-2 text-sm">Spent {size(pickedDay.spent)}</p>}
        {picked && pickedItems.length === 0 && <p className={muted}>Nothing due on {formatDay(picked)}.</p>}
        {picked && pickedItems.length > 0 && (
          <ul aria-label={`Due ${formatDay(picked)}`} className={rows}>
            {pickedItems.map((item, i) => (
              <li key={i} className={row}>
                <span className={rowMain}>
                  <span className={rowTitleWithTag}>
                    <span className={rowTitle}>{item.name}</span>
                    {item.kind === 'bill' && <span className={billBadge}>Bill</span>}
                    {item.is_transfer && <span className={transferBadge}>Transfer</span>}
                  </span>
                </span>
                {item.amount === null ? (
                  <span className={muted}>No minimum shared</span>
                ) : (
                  <span className={Number(item.amount) > 0 ? moneyIn : money}>{formatAmount(item.amount, 'USD')}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}
