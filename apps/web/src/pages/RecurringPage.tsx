import { RecurringList } from '../components/RecurringList'
import { pageTitle } from '../ui'

export function RecurringPage() {
  return (
    <>
      <h1 className={pageTitle}>Recurring</h1>
      <RecurringList />
    </>
  )
}
