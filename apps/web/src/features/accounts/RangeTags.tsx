import { addMonths, FIRST_MONTH } from '@/lib/dates'

export const RANGES = [
  { key: '1W', label: '1W', start: (today: string) => shiftDays(today, -7) },
  { key: '1M', label: '1M', start: (today: string) => `${addMonths(today.slice(0, 7), -1)}-${today.slice(8)}` },
  { key: 'all', label: 'Since Nov', start: () => `${FIRST_MONTH}-01` },
] as const

export type Range = (typeof RANGES)[number]

function shiftDays(day: string, days: number): string {
  const at = new Date(`${day}T00:00:00Z`)
  at.setUTCDate(at.getUTCDate() + days)
  return at.toISOString().slice(0, 10)
}

const tag =
  'rounded-full px-3 py-1 text-sm text-ink-muted ring-1 ring-line transition-colors duration-200 hover:text-ink aria-checked:bg-ink aria-checked:text-surface aria-checked:ring-ink'

/** The range the changes are measured over; the page and the account sheet show the same one. */
export function RangeTags({ range, onPick, className = '' }: { range: Range; onPick: (range: Range) => void; className?: string }) {
  return (
    <div role="radiogroup" aria-label="Range" className={`flex flex-wrap gap-1.5 ${className}`}>
      {RANGES.map((r) => (
        <button key={r.key} type="button" role="radio" aria-checked={r.key === range.key} className={tag} onClick={() => onPick(r)}>
          {r.label}
        </button>
      ))}
    </div>
  )
}
