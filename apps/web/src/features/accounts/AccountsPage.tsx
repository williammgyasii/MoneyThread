import { AccountsList } from './AccountsList'
import { useShell } from '@/app/layout/useShell'
import { pageTitle } from '@/lib/ui'

export function AccountsPage() {
  const { ledger, onUnlink } = useShell()

  return (
    <>
      <h1 className={pageTitle}>Accounts</h1>
      <AccountsList bankLinks={ledger.bank_links} accounts={ledger.accounts} onUnlink={onUnlink} />
    </>
  )
}
