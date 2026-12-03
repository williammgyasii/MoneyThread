import { useState } from 'react'
import './App.css'
import { useGetLedgerQuery, useSyncBanksMutation, useUnlinkBankMutation } from './api/ledgerApi'
import type { BankLink } from './api/schemas'
import { AccountsList } from './components/AccountsList'
import { BillsList } from './components/BillsList'
import { LinkBankButton } from './components/LinkBankButton'
import { RecurringList } from './components/RecurringList'
import { TransactionsList } from './components/TransactionsList'

function App() {
  const { data: ledger, isLoading, isError } = useGetLedgerQuery()
  const [syncBanks, { isLoading: refreshing }] = useSyncBanksMutation()
  const [unlinkBank] = useUnlinkBankMutation()
  const [notice, setNotice] = useState<string | null>(null)

  async function refresh() {
    setNotice(null)
    try {
      await syncBanks().unwrap()
    } catch {
      setNotice('Refreshing failed. Try again in a minute.')
    }
  }

  async function unlink(bankLink: BankLink) {
    if (!window.confirm(`Unlink ${bankLink.institution_name}? Its accounts and transactions will be removed.`)) return
    try {
      await unlinkBank(bankLink.id).unwrap()
    } catch {
      setNotice(`Unlinking ${bankLink.institution_name} failed. Try again in a minute.`)
    }
  }

  const linked = ledger !== undefined && ledger.bank_links.length > 0

  return (
    <main className="app">
      <header className="top">
        <h1>MoneyThread</h1>
        <div className="actions">
          {linked && (
            <button type="button" className="button" onClick={refresh} disabled={refreshing}>
              {refreshing ? 'Refreshing…' : 'Refresh'}
            </button>
          )}
          {ledger && <LinkBankButton onError={setNotice} />}
        </div>
      </header>

      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}

      {isLoading && <p className="muted">Loading…</p>}

      {isError && (
        <p role="alert" className="notice">
          Couldn't load your money. Check your connection and reload.
        </p>
      )}

      {ledger && !linked && <p className="empty">Link a bank to see your accounts and transactions here.</p>}

      {ledger && linked && (
        <div className="ledger">
          <div className="column">
            <AccountsList bankLinks={ledger.bank_links} accounts={ledger.accounts} onUnlink={unlink} />
            <BillsList />
            <RecurringList />
          </div>
          <TransactionsList transactions={ledger.transactions} />
        </div>
      )}
    </main>
  )
}

export default App
