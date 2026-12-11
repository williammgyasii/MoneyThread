import { useState } from 'react'
import { useSetBudgetMutation } from './api'
import { plainButton, primaryButton, quietButton } from '@/lib/ui'

// Whole dollars or cents, above zero: 300, 300.5, 300.50.
const AMOUNT = /^\d+(\.\d{1,2})?$/

function asAmount(typed: string): string | null {
  const trimmed = typed.trim().replace(/^\$/, '').replaceAll(',', '')
  return AMOUNT.test(trimmed) && Number(trimmed) > 0 ? Number(trimmed).toFixed(2) : null
}

// `start`: what the box opens holding when there's no amount yet.
type Props = { categoryId: string; name: string; amount: string | null; start?: string | null; onDone: () => void }

/** The amount box, in place on a category's row: Save, Cancel, and Clear when it has a budget. Escape cancels. */
export function SetBudget({ categoryId, name, amount, start = null, onDone }: Props) {
  const [typed, setTyped] = useState(amount ?? (start === null ? '' : String(Number(start))))
  const [problem, setProblem] = useState<string | null>(null)
  const [setBudget, { isLoading }] = useSetBudgetMutation()

  const save = (next: string | null) =>
    setBudget({ categoryId, amount: next })
      .unwrap()
      .then(onDone, () => setProblem('Couldn’t save that. Try again.'))

  return (
    <form
      aria-label={`Budget for ${name}`}
      className="flex flex-wrap items-center gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        const next = asAmount(typed)
        if (next === null) setProblem('Type an amount above $0, like 300 or 300.50.')
        else save(next)
      }}
    >
      <label className="flex items-center gap-1 rounded-lg px-2 py-1 ring-1 ring-line focus-within:ring-ink">
        <span className="text-ink-muted">$</span>
        <input
          aria-label={`Budget for ${name}`}
          autoFocus
          inputMode="decimal"
          className="w-24 bg-transparent tabular-nums outline-none"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          onKeyDown={(event) => event.key === 'Escape' && onDone()}
        />
      </label>
      <button type="submit" className={primaryButton} disabled={isLoading}>
        Save
      </button>
      <button type="button" className={plainButton} onClick={onDone}>
        Cancel
      </button>
      {amount !== null && (
        <button type="button" className={quietButton} disabled={isLoading} onClick={() => save(null)}>
          Clear budget
        </button>
      )}
      {problem && (
        <p role="alert" className="w-full text-xs text-loss">
          {problem}
        </p>
      )}
    </form>
  )
}
