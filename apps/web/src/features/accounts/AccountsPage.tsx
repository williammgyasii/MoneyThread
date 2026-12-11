import { ChevronRight } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { useShell } from '@/app/layout/useShell'
import { Logo } from '@/components/Logo'
import { localDay } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import { eyebrow, figure, money, muted, pageTitle, panel } from '@/lib/ui'
import { AccountSheet } from './AccountSheet'
import { useGetAccountHistoriesQuery } from './api'
import { ChangeBadge } from './ChangeBadge'
import { accountChange, byBank, groupAccounts, type Change } from './changes'
import { RANGES, RangeTags, type Range } from './RangeTags'
import type { Account } from './schemas'
import { accountLabel } from '@/lib/accounts'

const usd = (amount: number) => formatBalance(String(amount), 'USD')

/** A group's move as a badge: positive is better off, so for debts it reads as owing less. */
function groupChange(change: number, owed: boolean): Change | null {
  if (change === 0) return null
  return { amount: Math.abs(change), owedOrHeld: owed === change > 0 ? 'down' : 'up', good: change > 0 }
}

function Metric({ label, total, change, owed }: { label: string; total: number; change: number; owed: boolean }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className={eyebrow}>{label}</span>
      <span className={`${figure} truncate text-xl`}>{usd(total)}</span>
      <ChangeBadge change={groupChange(change, owed)} className="self-start" />
    </div>
  )
}

/** His accounts by type, with how each moved over the range he picks; one opens its own sheet. */
export function AccountsPage() {
  const { ledger, onUnlink } = useShell()
  const [params, setParams] = useSearchParams()
  const today = localDay()
  const range = RANGES.find((r) => r.key === params.get('range')) ?? RANGES[1]
  const since = range.start(today)
  const { data } = useGetAccountHistoriesQuery({ since, today })
  const histories = new Map((data?.accounts ?? []).map((h) => [h.id, h]))
  const groups = groupAccounts(ledger.accounts, histories)
  const netWorth = groups.reduce((sum, g) => sum + g.total, 0)
  const netChange = groups.reduce((sum, g) => sum + g.change, 0)
  const openId = params.get('open')
  const opened = ledger.accounts.find((a) => a.id === openId)
  const linkOf = (account: Account) => ledger.bank_links.find((b) => b.id === account.bank_link_id)
  const setParam = (key: string, value: string | null) =>
    setParams((current) => {
      const next = new URLSearchParams(current)
      if (value === null) next.delete(key)
      else next.set(key, value)
      return next
    })

  const pickRange = (picked: Range) => setParam('range', picked.key === '1M' ? null : picked.key)

  return (
    <>
      <h1 className={pageTitle}>Accounts</h1>
      <div className="sticky top-0 z-10 -mx-1 mb-3 bg-canvas/95 px-1 py-2 backdrop-blur">
        <RangeTags range={range} onPick={pickRange} />
      </div>
      <section aria-label="Totals" className={`${panel} mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4`}>
        <Metric label="Net worth" total={Math.round(netWorth * 100) / 100} change={Math.round(netChange * 100) / 100} owed={false} />
        {groups
          .filter((g) => g.key !== 'other')
          .slice(0, 3)
          .map((g) => (
            <Metric key={g.key} label={g.label} total={g.total} change={g.change} owed={g.key === 'credit' || g.key === 'loan'} />
          ))}
      </section>
      <div className="grid gap-4">
        {groups.map((g) => (
          <section key={g.key} aria-labelledby={`group-${g.key}`} className={panel}>
            <div className="mb-2 flex items-baseline justify-between gap-3">
              <h2 id={`group-${g.key}`} className="text-sm font-semibold">
                {g.label}
              </h2>
              <span className={figure}>{usd(g.total)}</span>
            </div>
            <div className="grid gap-3">
              {byBank(g.accounts).map((bank) => {
                const link = linkOf(bank.accounts[0])
                return (
                  <section key={bank.name} aria-label={`${g.label} at ${bank.name}`}>
                    <div className="flex min-w-0 items-center gap-2 border-b border-line px-1 pb-1.5">
                      <Logo src={link?.logo_url ?? null} name={bank.name} color={link?.primary_color ?? null} tone="solid" className="size-5 shrink-0" />
                      <span className={`${muted} min-w-0 flex-1 truncate text-xs font-medium`}>{bank.name}</span>
                      {bank.accounts.length > 1 && <span className={`${muted} shrink-0 text-xs tabular-nums`}>{usd(bank.total)}</span>}
                    </div>
                    <ul className="divide-y divide-line">
                      {bank.accounts.map((account) => (
                        <li key={account.id}>
                          <button
                            type="button"
                            onClick={() => setParam('open', account.id)}
                            className="flex w-full min-w-0 items-center gap-3 rounded-md py-2.5 pl-8 pr-1 text-left text-sm transition-colors hover:bg-raised"
                          >
                            <span className="min-w-0 flex-1 truncate font-medium">{accountLabel(account)}</span>
                            <ChangeBadge change={accountChange(account, histories.get(account.id))} className="shrink-0" />
                            <span className={`${money} w-28 shrink-0 text-right`}>{formatBalance(account.current_balance, account.iso_currency_code)}</span>
                            <ChevronRight aria-hidden className="size-4 shrink-0 text-ink-muted" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </section>
                )
              })}
            </div>
          </section>
        ))}
      </div>
      <AccountSheet
        account={opened}
        bankLink={opened ? linkOf(opened) : undefined}
        history={opened ? histories.get(opened.id) : undefined}
        range={range}
        onPickRange={pickRange}
        onUnlink={onUnlink}
        onClose={() => setParam('open', null)}
      />
    </>
  )
}
