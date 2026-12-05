import { RecurringList } from './RecurringList'
import { pageTitle } from '@/lib/ui'

export function RecurringPage() {
  return (
    <>
      <h1 className={pageTitle}>Recurring</h1>
      <RecurringList />
    </>
  )
}
