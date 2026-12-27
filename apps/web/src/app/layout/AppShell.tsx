import { useState } from 'react'
import { Outlet } from 'react-router'
import { useGetLedgerQuery } from '@/features/accounts/api'
import { useGetMeQuery, useSyncBanksMutation, useUnlinkBankMutation } from '@/features/banks/api'
import { ReconnectBanks } from '@/features/banks/ReconnectBanks'
import { CoinPanel } from '@/features/coin/CoinPanel'
import { useCoin } from '@/features/coin/useCoin'
import type { BankLink, Refreshed } from '@/features/banks/schemas'
import { PayerBar } from '@/features/payers/PayerBar'
import { notice } from '@/lib/ui'
import { Sidebar } from './Sidebar'
import type { ShellContext } from './useShell'

// What Refresh says when Plaid refused some banks; the others were still brought up to date.
function notSyncedMessage(refreshed: Refreshed): string | null {
  const [first] = refreshed.not_synced
  if (first === undefined) return null
  const names = refreshed.not_synced.map((bank) => bank.institution_name).join(' and ')
  if (refreshed.not_synced.every((bank) => bank.needs_login)) {
    return `${names} ${refreshed.not_synced.length === 1 ? 'needs' : 'need'} you to sign in again. Everything else is up to date.`
  }
  return `${names} couldn’t be reached. Try again in a minute.`
}

/** The frame around every page: the sidebar (with Refresh and Link a bank), the page itself, and Coin beside it. */
export function AppShell() {
  const { data: ledger, isLoading, isError } = useGetLedgerQuery()
  const { data: me } = useGetMeQuery()
  const locked = me?.bank_links_locked === true
  const [syncBanks, { isLoading: refreshing }] = useSyncBanksMutation()
  const [unlinkBank] = useUnlinkBankMutation()
  const [message, setMessage] = useState<string | null>(null)
  const [coinOpen, setCoinOpen] = useState(false)
  const coin = useCoin()

  async function refresh() {
    setMessage(null)
    try {
      setMessage(notSyncedMessage(await syncBanks().unwrap()))
    } catch {
      setMessage('Refreshing failed. Try again in a minute.')
    }
  }

  async function unlink(bankLink: BankLink) {
    if (!window.confirm(`Unlink ${bankLink.institution_name}? Its accounts and transactions will be removed.`)) return
    try {
      await unlinkBank(bankLink.id).unwrap()
    } catch {
      setMessage(`Unlinking ${bankLink.institution_name} failed. Try again in a minute.`)
    }
  }

  const linked = ledger !== undefined && ledger.bank_links.length > 0

  return (
    <div className="min-h-dvh md:flex">
      <Sidebar
        bank={ledger ? { linked, canLink: !locked, refreshing, onRefresh: refresh, onLinkError: setMessage } : null}
        coin={me?.coin ? { open: coinOpen, onToggle: () => setCoinOpen((open) => !open) } : null}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 pb-28 pt-3 md:px-6 md:pb-10 md:pt-6">
          <ReconnectBanks bankLinks={ledger?.bank_links ?? []} canReconnect={!locked} onReconnected={refresh} onError={setMessage} />
          {linked && <PayerBar />}

          {message && (
            <p role="status" className={`${notice} mb-4`}>
              {message}
            </p>
          )}

          {isLoading && <p className="text-ink-muted">Loading…</p>}

          {isError && (
            <p role="alert" className={notice}>
              Couldn't load your money. Check your connection and reload.
            </p>
          )}

          {ledger && !linked && (
            <p className="mt-16 text-center text-lg text-ink-muted">Link a bank to see your accounts and transactions here.</p>
          )}

          {ledger && linked && <Outlet context={{ ledger, onUnlink: locked ? null : unlink } satisfies ShellContext} />}
        </main>
      </div>

      {me?.coin && coinOpen && <CoinPanel coin={coin} onClose={() => setCoinOpen(false)} />}
    </div>
  )
}
