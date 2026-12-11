import { plainButton, primaryButton } from '@/lib/ui'
import { useAnswerRecurringMutation, useGetRecurringQuery } from './api'
import { streamDetails, streamName } from './streams'

/** One stream Plaid has only just spotted at a time: he says whether it's recurring, and it isn't asked again. */
export function RecurringQuestion() {
  const { data } = useGetRecurringQuery()
  const [answer, { isLoading, isError }] = useAnswerRecurringMutation()
  const asked = data?.streams.find((stream) => stream.ask)
  if (!asked) return null
  const title = `Is ${streamName(asked)} recurring?`

  return (
    <section aria-label={title} className="mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-brand/10 p-4 ring-1 ring-brand/25">
      <div className="min-w-0 flex-1">
        <h2 className="text-sm font-semibold">{title}</h2>
        <p className="text-sm text-ink-muted">{streamDetails(asked)}</p>
        <p className="mt-1 text-xs text-ink-muted">Plaid has only just spotted it. No takes it off Recurring and the calendars.</p>
        {isError && <p className="mt-1 text-xs text-loss">That didn’t save. Try again in a moment.</p>}
      </div>
      <div className="flex gap-2">
        <button type="button" className={primaryButton} disabled={isLoading} onClick={() => void answer({ id: asked.id, recurring: true })}>
          Yes, it’s recurring
        </button>
        <button type="button" className={plainButton} disabled={isLoading} onClick={() => void answer({ id: asked.id, recurring: false })}>
          No
        </button>
      </div>
    </section>
  )
}
