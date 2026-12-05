import { AccountsList } from '../components/AccountsList'
import { useShell } from '../layout/useShell'
import { pageTitle } from '../ui'

export function AccountsPage() {
  const { ledger, onUnlink } = useShell()

  return (
    <>
      <h1 className={pageTitle}>Accounts</h1>
      <AccountsList bankLinks={ledger.bank_links} accounts={ledger.accounts} onUnlink={onUnlink} />
    </>
  )
}
