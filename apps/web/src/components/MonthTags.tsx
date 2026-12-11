import { localDay, monthTag, recentMonths } from '@/lib/dates'

const tag =
  'rounded-full px-3 py-1 text-sm text-ink-muted ring-1 ring-line transition-colors duration-200 hover:text-ink aria-pressed:bg-ink aria-pressed:text-surface aria-pressed:ring-ink'

type Props = {
  // Months as 2026-12, in the order he tagged them; none means every month.
  selected: string[]
  onChange: (months: string[]) => void
  today?: string
}

/** All, then the last six months: tag one or several and they add up; All clears the tags. */
export function MonthTags({ selected, onChange, today = localDay() }: Props) {
  const recent = recentMonths(today)
  const older = selected.filter((month) => !recent.includes(month)).sort().reverse()
  const toggle = (month: string) =>
    onChange(selected.includes(month) ? selected.filter((picked) => picked !== month) : [...selected, month])

  return (
    <div role="group" aria-label="Months" className="flex flex-wrap gap-1.5">
      <button type="button" aria-pressed={selected.length === 0} className={tag} onClick={() => onChange([])}>
        All
      </button>
      {[...recent, ...older].map((month) => (
        <button key={month} type="button" aria-pressed={selected.includes(month)} className={tag} onClick={() => toggle(month)}>
          {monthTag(month, today)}
        </button>
      ))}
    </div>
  )
}
