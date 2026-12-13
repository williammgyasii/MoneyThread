import { weekLabel, weeksOf } from '@/lib/weeks'

const tag =
  'rounded-full px-2.5 py-0.5 text-xs text-ink-muted ring-1 ring-line transition-colors duration-200 hover:text-ink aria-pressed:bg-ink aria-pressed:text-surface aria-pressed:ring-ink'

type Props = {
  month: string
  // The picked week's first day (2026-12-07); null is the whole month.
  selected: string | null
  onChange: (week: string | null) => void
}

/** The month's weeks, Monday to Sunday: pick one to see only it, pick it again for the whole month. */
export function WeekTags({ month, selected, onChange }: Props) {
  return (
    <div role="group" aria-label="Weeks" className="flex flex-wrap gap-1.5">
      {weeksOf(month).map((week) => (
        <button
          key={week.start}
          type="button"
          aria-pressed={selected === week.start}
          className={tag}
          onClick={() => onChange(selected === week.start ? null : week.start)}
        >
          {weekLabel(week)}
        </button>
      ))}
    </div>
  )
}
