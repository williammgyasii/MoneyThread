import { TransactionsList } from '../components/TransactionsList'
import { useShell } from '../layout/useShell'
import { pageTitle } from '../ui'

export function TransactionsPage() {
  const { ledger } = useShell()

  return (
    <>
      <h1 className={pageTitle}>Transactions</h1>
      <TransactionsList transactions={ledger.transactions} />
    </>
  )
}
