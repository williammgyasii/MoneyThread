import { useState, type FormEvent } from 'react'
import { formatDay } from '@/lib/dates'
import { muted, primaryButton } from '@/lib/ui'
import { useGetRecurringQuery, useMarkRecurringMutation } from './api'
import type { RecurringStream } from './schemas'
import { FREQUENCY_LABELS, streamFor } from './streams'

const MAX_PURPOSE_LENGTH = 500
const field = 'rounded-md bg-surface p-2 text-sm text-ink ring-1 ring-line focus-visible:outline-2 focus-visible:outline-ink'
const label = 'grid gap-1 text-xs font-medium text-ink-muted'

type Props = {
  transaction: { id: string; shown_name: string; amount: string; note: string | null }
  // The one he marked before, to change; undefined for a new one.
  current: RecurringStream | undefined
}

/** How often a transaction repeats and what it's for; once saved, when the next one is due. */
export function MakeRecurring({ transaction, current }: Props) {
  const [frequency, setFrequency] = useState(current?.frequency ?? 'MONTHLY')
  const [purpose, setPurpose] = useState((current ? current.purpose : transaction.note) ?? '')
  const [mark, { isLoading, isError, isSuccess }] = useMarkRecurringMutation()
  const { data, isFetching } = useGetRecurringQuery()
  const saved = isSuccess && !isFetching ? streamFor(data, transaction) : undefined

  function save(event: FormEvent) {
    event.preventDefault()
    void mark({ transaction_id: transaction.id, frequency, purpose })
  }

  if (isSuccess) {
    return (
      <p role="status" className="text-sm">
        {transaction.shown_name} is on Recurring.{saved?.predicted_next_date && ` Next one: ${formatDay(saved.predicted_next_date)}.`}
      </p>
    )
  }

  return (
    <form className="grid gap-3" onSubmit={save}>
      <label className={label}>
        How often
        <select value={frequency} onChange={(event) => setFrequency(event.target.value)} className={field}>
          {Object.entries(FREQUENCY_LABELS).map(([value, words]) => (
            <option key={value} value={value}>
              {words}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        What’s it for?
        <textarea
          value={purpose}
          maxLength={MAX_PURPOSE_LENGTH}
          rows={2}
          placeholder="Optional, e.g. For my sister"
          onChange={(event) => setPurpose(event.target.value)}
          className={`${field} resize-none`}
        />
      </label>
      <p className={muted}>Later payments with this name join it, whatever the amount.</p>
      {isError && (
        <p role="alert" className="text-sm text-loss">
          Couldn’t save it. Try again.
        </p>
      )}
      <button type="submit" className={`${primaryButton} justify-self-end`} disabled={isLoading}>
        {current ? 'Save' : 'Make recurring'}
      </button>
    </form>
  )
}
