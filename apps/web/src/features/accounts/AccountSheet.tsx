import { lazy, Suspense } from 'react'
import { Logo } from '@/components/Logo'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import type { BankLink } from '@/features/banks/schemas'
import { FilteredRows } from '@/features/transactions/FilteredRows'
import { formatAgo, formatDateTime, formatMoment } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import { figure, muted, panelTitle, quietButton } from '@/lib/ui'
import { ChangeBadge } from './ChangeBadge'
import { accountChange } from './changes'
import { RangeTags, type Range } from './RangeTags'
import type { Account, AccountHistory } from './schemas'
import { accountLabel } from '@/lib/accounts'

const NetWorthChart = lazy(() => import('@/features/home/components/charts').then((charts) => ({ default: charts.NetWorthChart })))

type Props = {
  account: Account | undefined
  bankLink: BankLink | undefined
  history: AccountHistory | undefined
  range: Range
  onPickRange: (range: Range) => void
  onUnlink: ((bankLink: BankLink) => void) | null
  onClose: () => void
}

/** One account: its balance and how it moved over the range, its line, and its rows. */
export function AccountSheet({ account, bankLink, history, range, onPickRange, onUnlink, onClose }: Props) {
  return (
    <Sheet open={account !== undefined} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="gap-0 overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-lg">
        {account && (
          <>
            <SheetHeader className="gap-1 border-b border-line p-6">
              <div className="flex min-w-0 items-center gap-2.5">
                <Logo src={bankLink?.logo_url ?? null} name={account.institution_name} color={bankLink?.primary_color ?? null} tone="solid" className="size-6 shrink-0" />
                <SheetTitle className="truncate text-lg font-semibold">{accountLabel(account)}</SheetTitle>
              </div>
              <SheetDescription>
                {account.institution_name}
                {bankLink?.plaid_checked_at && (
                  <span title={`Plaid last reached ${account.institution_name} at ${formatDateTime(bankLink.plaid_checked_at)}`}> · Plaid checked {formatAgo(bankLink.plaid_checked_at)}</span>
                )}
                {account.balance_as_of && ` · balance as of ${formatMoment(account.balance_as_of)}`}
              </SheetDescription>
            </SheetHeader>
            <div className="grid grid-cols-[minmax(0,1fr)] gap-6 p-6">
              <RangeTags range={range} onPick={onPickRange} />
              <div className="flex flex-wrap items-center gap-3">
                <span className={`${figure} text-2xl`}>{formatBalance(account.current_balance, account.iso_currency_code)}</span>
                <ChangeBadge change={accountChange(account, history)} />
                <span className={muted}>{range.key === 'all' ? 'since Nov 1' : `in ${range.label}`}</span>
              </div>
              {history && history.points.length > 1 && (
                <figure aria-label="Balance">
                  <Suspense fallback={<div className="h-[140px]" />}>
                    <NetWorthChart points={history.points.map((p) => ({ date: p.date, net_worth: p.balance, estimated: p.estimated }))} height={140} label="Balance" />
                  </Suspense>
                </figure>
              )}
              <section aria-labelledby="account-rows">
                <h3 id="account-rows" className={`${panelTitle} mb-1`}>
                  Transactions
                </h3>
                <FilteredRows label={`Transactions in ${account.name}`} filters={{ accounts: [account.id] }} empty="No settled rows yet." />
              </section>
              {onUnlink && bankLink && (
                <button type="button" className={`${quietButton} justify-self-start`} aria-label={`Unlink ${bankLink.institution_name}`} onClick={() => onUnlink(bankLink)}>
                  Unlink {bankLink.institution_name}
                </button>
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}
