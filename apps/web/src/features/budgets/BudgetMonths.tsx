import { addMonths, FIRST_MONTH, monthTag } from '@/lib/dates'

const tag =
  'rounded-full px-3 py-1 text-sm text-ink-muted ring-1 ring-line transition-colors duration-200 hover:text-ink aria-checked:bg-ink aria-checked:text-surface aria-checked:ring-ink'

type Props = { month: string; thisMonth: string; today: string; onPick: (month: string) => void }

/** One tag per month from the first to this one, newest first; one is picked at a time. */
export function BudgetMonths({ month, thisMonth, today, onPick }: Props) {
  const months: string[] = []
  for (let at = thisMonth; at >= FIRST_MONTH; at = addMonths(at, -1)) months.push(at)
  return (
    <div role="radiogroup" aria-label="Month" className="mb-4 flex flex-wrap gap-1.5">
      {months.map((at) => (
        <button key={at} type="button" role="radio" aria-checked={at === month} className={tag} onClick={() => onPick(at)}>
          {monthTag(at, today)}
        </button>
      ))}
    </div>
  )
}
