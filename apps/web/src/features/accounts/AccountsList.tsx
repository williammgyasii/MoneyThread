import type { Account } from './schemas'
import { Logo } from '@/components/Logo'
import type { BankLink } from '@/features/banks/schemas'
import { formatAgo, formatDateTime, formatMoment } from '@/lib/dates'
import { formatBalance } from '@/lib/money'
import { money, panel, quietButton, row, rowMain, rows, rowSub, rowTitle } from '@/lib/ui'

type Props = {
  bankLinks: BankLink[]
  accounts: Account[]
  onUnlink: ((bankLink: BankLink) => void) | null
}

export function AccountsList({ bankLinks, accounts, onUnlink }: Props) {
  return (
    <section aria-label="Accounts" className={panel}>
      <div className="space-y-5">
        {bankLinks.map((bankLink) => (
          <div key={bankLink.id}>
            <div className="flex items-center justify-between">
              <div className="flex min-w-0 items-center gap-2">
                <Logo src={bankLink.logo_url} name={bankLink.institution_name} color={bankLink.primary_color} tone="solid" className="size-6" />
                <div className="min-w-0">
                  <h3 className="truncate text-sm font-semibold">{bankLink.institution_name}</h3>
                  {bankLink.plaid_checked_at && (
                    <p
                      className="text-xs text-ink-muted"
                      title={`Plaid last reached ${bankLink.institution_name} at ${formatDateTime(bankLink.plaid_checked_at)}`}
                    >
                      Plaid checked {formatAgo(bankLink.plaid_checked_at)}
                    </p>
                  )}
                </div>
              </div>
              {onUnlink && (
                <button
                  type="button"
                  className={quietButton}
                  aria-label={`Unlink ${bankLink.institution_name}`}
                  onClick={() => onUnlink(bankLink)}
                >
                  Unlink
                </button>
              )}
            </div>
            <ul className={rows}>
              {accounts
                .filter((account) => account.bank_link_id === bankLink.id)
                .map((account) => (
                  <li key={account.id} className={row}>
                    <span className={rowMain}>
                      <span className={rowTitle}>
                        {account.mask ? `${account.name} ••${account.mask}` : account.name}
                      </span>
                      <span className={rowSub}>
                        {[
                          account.subtype ?? account.type,
                          account.balance_as_of && `as of ${formatMoment(account.balance_as_of)}`,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </span>
                    </span>
                    <span className={money}>{formatBalance(account.current_balance, account.iso_currency_code)}</span>
                  </li>
                ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}
