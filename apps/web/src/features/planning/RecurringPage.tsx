import { localDay } from '@/lib/dates'
import { muted, pageTitle, panel } from '@/lib/ui'
import { useGetRecurringQuery } from './api'
import { RecurringCalendar } from './RecurringCalendar'
import { RecurringQuestion } from './RecurringQuestion'

export function RecurringPage() {
  const { data, isError } = useGetRecurringQuery()

  return (
    <>
      <h1 className={pageTitle}>Recurring</h1>
      <section aria-label="Recurring">
        {isError && <p className={`${panel} ${muted} mb-4`}>Couldn't load your recurring money. Press Refresh to try again.</p>}
        {data && data.streams.length === 0 && data.hidden.length === 0 && (
          <p className={`${panel} ${muted} mb-4`}>Plaid needs a few months of transactions to spot money that comes and goes on a schedule.</p>
        )}
        <RecurringQuestion />
        <RecurringCalendar today={localDay()} />
      </section>
    </>
  )
}
