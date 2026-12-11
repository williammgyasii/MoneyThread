import { useState } from 'react'
import { useGetCategoriesQuery } from '@/features/categories/api'
import { categoriesById } from '@/features/categories/schemas'
import { useGetCalendarQuery } from '@/features/home/api'
import type { CalendarItem } from '@/features/home/schemas'
import { addMonths, blanksAfter, blanksBefore, daysIn, formatMonthName, formatMonthTitle } from '@/lib/dates'
import { formatCompact } from '@/lib/money'
import { muted, panel, quietButton } from '@/lib/ui'
import { useGetRecurringQuery } from './api'
import { RecurringDay } from './RecurringDay'
import { RecurringHidden } from './RecurringHidden'
import { BILL_COLOR, streamColor } from './streams'
import { DUE_STATE, type DueState } from '@/lib/dueState'

const LATE_COLOR = '#b7791f'
// Paid is solid; what hasn't happened yet is dashed and pale, so it doesn't read as money already moved.
const CHIP_LOOK: Record<DueState, string> = {
  paid: '',
  upcoming: 'border border-dashed text-ink-muted',
  late: 'border border-dashed text-warn',
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const SHOWN = 3

function weeks<T>(cells: T[]): T[][] {
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7))
}

/** A large month of what's due: each recurring payment and bill on its day, in its category's colour. A day opens below,
and what he said isn't recurring folds away under it. */
export function RecurringCalendar({ today }: { today: string }) {
  const [month, setMonth] = useState(today.slice(0, 7))
  const [picked, setPicked] = useState<string | null>(today)
  const { data, isError } = useGetCalendarQuery({ month, today })
  const { data: categories } = useGetCategoriesQuery()
  const { data: recurring } = useGetRecurringQuery()
  const streams = new Map(recurring?.streams.map((stream) => [stream.id, stream]))
  const named = categoriesById(categories)
  const items = new Map((data?.month === month ? data.days : []).map((day) => [day.date, day.items]))
  const monthName = formatMonthName(month)
  const cells = [...Array<null>(blanksBefore(month)).fill(null), ...daysIn(month), ...Array<null>(blanksAfter(month)).fill(null)]
  const color = (item: CalendarItem) => (item.kind === 'bill' ? BILL_COLOR : streamColor(item.category_id, item.amount, named))
  const dayLabel = (date: string) => `${Number(date.slice(8))} ${monthName}`
  const turn = (by: number) => {
    setMonth(addMonths(month, by))
    setPicked(null)
  }
  const backToToday = () => {
    setMonth(today.slice(0, 7))
    setPicked(today)
  }

  return (
    <section aria-label="Recurring calendar" className={`${panel} min-w-0`}>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold">{formatMonthTitle(month)}</h2>
        <div className="flex items-center gap-1">
          <button type="button" className={`${quietButton} font-medium text-brand ring-1 ring-brand/30`} onClick={backToToday}>
            Today
          </button>
          <button type="button" aria-label="Previous month" className={quietButton} onClick={() => turn(-1)}>
            ‹
          </button>
          <button type="button" aria-label="Next month" className={quietButton} onClick={() => turn(1)}>
            ›
          </button>
        </div>
      </div>
      {isError && <p className={muted}>Couldn't load the calendar. Press Refresh to try again.</p>}
      <div role="table" aria-label={`Due in ${monthName}`} className="overflow-hidden rounded-lg ring-1 ring-line">
        <div role="row" className="grid grid-cols-7 bg-brand/10">
          {WEEKDAYS.map((weekday) => (
            <span key={weekday} role="columnheader" className="px-2 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-brand">
              {weekday}
            </span>
          ))}
        </div>
        {weeks(cells).map((week, w) => (
          <div key={w} role="row" className="grid grid-cols-7 gap-px border-t border-line bg-line">
            {week.map((date, d) => {
              if (date === null) return <span key={`blank-${d}`} role="cell" aria-label="" className="min-h-24 bg-canvas" />
              const due = items.get(date) ?? []
              const isPicked = date === picked
              const weekend = d === 0 || d === 6
              return (
                <div key={date} role="cell" className="flex min-w-0">
                  <button
                    type="button"
                    aria-pressed={isPicked}
                    aria-label={`${dayLabel(date)}${due.length ? `, ${due.length} due` : ''}`}
                    onClick={() => setPicked(date)}
                    className={`flex min-h-24 w-full min-w-0 flex-col gap-1 p-1.5 text-left transition-colors hover:bg-raised ${isPicked ? 'relative z-10 rounded-lg bg-brand/10 ring-2 ring-brand' : weekend ? 'bg-raised/70' : 'bg-surface'}`}
                  >
                    <span
                      className={`grid size-5 place-items-center rounded-full text-[11px] tabular-nums ${date === today ? 'bg-brand font-semibold text-white' : 'text-ink-muted'}`}
                    >
                      {Number(date.slice(8))}
                    </span>
                    {due.slice(0, SHOWN).map((item, i) => {
                      const shade = item.state === 'late' ? LATE_COLOR : color(item)
                      const income = Number(item.amount) > 0
                      return (
                        <span
                          key={i}
                          data-chip
                          data-income={income || undefined}
                          data-state={item.state ?? undefined}
                          title={item.state ? `${item.name} · ${DUE_STATE[item.state].word}` : item.name}
                          className={`flex w-full min-w-0 items-baseline justify-between gap-1 rounded border-l-[3px] px-1 py-0.5 text-[11px] font-medium leading-tight ${CHIP_LOOK[item.state ?? 'paid']}`}
                          style={{ borderLeftColor: shade, backgroundColor: `${shade}${item.state === 'paid' || !item.state ? '40' : '14'}`, borderColor: item.state && item.state !== 'paid' ? shade : undefined }}
                        >
                          <span className="min-w-0 truncate">
                            {item.state === 'paid' && <span aria-hidden>✓ </span>}
                            {item.name}
                          </span>
                          {item.amount !== null && (
                            <span className={`shrink-0 tabular-nums ${income ? 'font-semibold text-gain' : 'text-ink-muted'}`}>
                              {income ? '+' : ''}
                              {formatCompact(item.amount)}
                            </span>
                          )}
                        </span>
                      )
                    })}
                    {due.length > SHOWN && <span className="text-[10px] text-ink-muted">+{due.length - SHOWN} more</span>}
                  </button>
                </div>
              )
            })}
          </div>
        ))}
      </div>
      <p className={`${muted} mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs`}>
        <span>Each payment shows in its category’s colour.</span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="size-2 rounded-full" style={{ backgroundColor: BILL_COLOR }} /> Card and loan bills
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="font-semibold text-gain">+</span> Money coming in
        </span>
        <span>✓ Paid</span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2.5 w-4 rounded-sm border border-dashed border-ink-muted" /> Upcoming
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2.5 w-4 rounded-sm border border-dashed" style={{ borderColor: LATE_COLOR }} /> Not in yet
        </span>
        <span>Click a day for details.</span>
      </p>
      {picked && (
        <RecurringDay label={dayLabel(picked)} due={items.get(picked) ?? []} streams={streams} named={named} color={color} onClose={() => setPicked(null)} />
      )}
      <RecurringHidden hidden={recurring?.hidden ?? []} />
    </section>
  )
}
