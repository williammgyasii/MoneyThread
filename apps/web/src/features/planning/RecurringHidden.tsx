import { useState } from 'react'
import { formatAmount } from '@/lib/money'
import { quietButton, row, rowMain, rows, rowSub, rowTitle, rowTitleWithTag, transferBadge } from '@/lib/ui'
import { useAnswerRecurringMutation, useUnmarkRecurringMutation } from './api'
import type { RecurringStream } from './schemas'
import { frequencyLabel } from './streams'

/** What he said isn't recurring, folded away under the calendar, each with a way back. */
export function RecurringHidden({ hidden }: { hidden: RecurringStream[] }) {
  const [open, setOpen] = useState(false)
  const [answer] = useAnswerRecurringMutation()
  const [unmark] = useUnmarkRecurringMutation()
  if (hidden.length === 0) return null

  return (
    <div className="mt-3">
      <button type="button" aria-expanded={open} className={quietButton} onClick={() => setOpen(!open)}>
        Hidden ({hidden.length})
      </button>
      {open && (
        <ul aria-label="Not recurring" className={`${rows} mt-1`}>
          {hidden.map((stream) => (
            <li key={stream.id} className={row}>
              <span className={rowMain}>
                <span className={rowTitleWithTag}>
                  <span className={`${rowTitle} text-ink-muted line-through decoration-ink-muted/40`}>{stream.shown_name}</span>
                  <span className={transferBadge}>{stream.cancelled ? 'Cancelled' : 'Not recurring'}</span>
                </span>
                <span className={rowSub}>{frequencyLabel(stream.frequency)}</span>
              </span>
              <span className="shrink-0 tabular-nums text-ink-muted">
                {formatAmount(stream.average_amount, stream.iso_currency_code)}
              </span>
              <button
                type="button"
                aria-label={`Show ${stream.shown_name} again`}
                className={quietButton}
                onClick={() => void answer({ id: stream.id, recurring: true })}
              >
                Show again
              </button>
              {stream.yours && (
                <button type="button" aria-label={`Remove ${stream.shown_name}`} className={quietButton} onClick={() => void unmark(stream.id)}>
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
