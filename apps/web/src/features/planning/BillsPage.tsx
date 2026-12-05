import { BillsList } from './BillsList'
import { pageTitle } from '@/lib/ui'

export function BillsPage() {
  return (
    <>
      <h1 className={pageTitle}>Bills</h1>
      <BillsList />
    </>
  )
}
