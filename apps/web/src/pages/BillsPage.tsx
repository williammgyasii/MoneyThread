import { BillsList } from '../components/BillsList'
import { pageTitle } from '../ui'

export function BillsPage() {
  return (
    <>
      <h1 className={pageTitle}>Bills</h1>
      <BillsList />
    </>
  )
}
